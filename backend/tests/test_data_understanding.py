import json
from uuid import uuid4

import pytest
from fastapi import BackgroundTasks
from fastapi.testclient import TestClient

from app import main
from app.ai.contracts import LLMCompletionResponse
from app.main import app
from app.services.data_engine import assess_quality, parse_csv
from app.services.data_understanding import DataUnderstandingService
from app.services.job_inputs import job_input_ref, save_job_input
from app.services.storage import InMemoryObjectStorage
from app.worker.job_processing import DataUnderstandingProcessingHandler


def test_data_understanding_worker_resolves_scoped_input_before_execution():
    calls = []

    class Projects:
        def project_id_for_job(self, job_id):
            assert job_id == "job_understanding"
            return "project-1"

    handler = DataUnderstandingProcessingHandler(
        Projects(),
        lambda job, project_id: "dataset-1" if job.workspace_id == "workspace" and project_id == "project-1" else None,
        lambda *args: calls.append(args),
    )
    job = type("Job", (), {"id": "job_understanding", "workspace_id": "workspace"})()

    handler(job)

    assert calls == [("workspace", "project-1", "dataset-1", job)]


def test_persistent_data_understanding_dispatches_to_redis_without_api_background_task(monkeypatch):
    queued = []
    monkeypatch.setattr(main, "PERSISTENT_IMPORT_WORKFLOW", object())
    monkeypatch.setattr(main, "RedisJobQueue", lambda _url: type("Queue", (), {"enqueue": lambda self, job_id: queued.append(job_id)})())
    background_tasks = BackgroundTasks()
    workflows = main.WorkflowRepository()
    job = workflows.create_job("workspace", ["dataset-1"], current_step="data-understanding-planning")

    main.dispatch_data_understanding_job(background_tasks, "workspace", "project-1", "dataset-1", workflows, job)

    assert queued == [job.id]
    assert background_tasks.tasks == []


def test_persistent_data_understanding_retry_returns_to_redis_queue(monkeypatch):
    storage = InMemoryObjectStorage()
    workflows = main.WorkflowRepository()
    job = workflows.create_job("workspace", ["dataset-1"], current_step="data-understanding-fields")
    workflows.transition(job.id, "RUNNING")
    workflows.fail(job.id, "WORKFLOW_TIMEOUT")
    save_job_input(
        storage,
        workspace_id="workspace",
        project_id="project-1",
        job_id=job.id,
        job_type="data-understanding",
        payload={"dataset_id": "dataset-1"},
    )
    queued = []

    class Projects:
        def get_project(self, _workspace_id, _project_id):
            return {"id": "project-1"}

    monkeypatch.setattr(main, "OBJECT_STORAGE", storage)
    monkeypatch.setattr(main, "REVIEW_WORKFLOWS", workflows)
    monkeypatch.setattr(main, "PERSISTENT_IMPORT_WORKFLOW", object())
    monkeypatch.setattr(main, "company_project_repository", lambda: Projects())
    monkeypatch.setattr(main, "project_workflow_jobs", lambda *_: [workflows.get(job.id)])
    monkeypatch.setattr(main, "RedisJobQueue", lambda _url: type("Queue", (), {"enqueue": lambda self, job_id: queued.append(job_id)})())

    response = TestClient(app).post("/api/workspaces/workspace/projects/project-1/jobs/{0}/retry".format(job.id))

    assert response.status_code == 202
    assert response.json()["state"] == "QUEUED"
    assert response.json()["retry_count"] == 1
    assert queued == [job.id]


def sample_dataset():
    dataset = parse_csv("sales.csv", b"customer_id,tarih,satis_tl,bolge\n1,01.08.2026,120,Ankara\n2,02.08.2026,150,Izmir\n", "ws_1")
    assess_quality(dataset)
    return dataset


def test_data_understanding_fallback_uses_only_safe_profile():
    result = DataUnderstandingService().understand(sample_dataset())

    assert result["state"] == "FALLBACK"
    assert result["error_code"] == "LLM_NOT_CONFIGURED"
    assert result["profile"]["row_count"] == 2
    assert {item["semantic_type"] for item in result["fields"]} >= {"identifier", "date", "metric", "category"}
    assert "120" not in json.dumps(result)


def test_data_understanding_rejects_ai_schema_that_introduces_a_field():
    class Provider:
        def complete(self, _request):
            return LLMCompletionResponse(json.dumps({"fields": [{"name": "invented", "semantic_type": "metric", "confidence": 99, "reason": "no"}]}))

    result = DataUnderstandingService(Provider()).understand(sample_dataset())

    assert result["state"] == "FALLBACK"
    assert result["error_code"] == "LLM_OUTPUT_REJECTED"


def test_data_understanding_accepts_a_schema_valid_fake_provider_response():
    class Provider:
        def complete(self, _request):
            return LLMCompletionResponse(json.dumps({"fields": [
                {"name": "customer_id", "semantic_type": "identifier", "confidence": 95, "reason": "Kimlik alanı."},
                {"name": "tarih", "semantic_type": "date", "confidence": 90, "reason": "Tarih alanı."},
                {"name": "satis_tl", "semantic_type": "metric", "confidence": 92, "reason": "Sayısal ölçüm."},
                {"name": "bolge", "semantic_type": "category", "confidence": 80, "reason": "Kırılım alanı."},
            ]}))

    result = DataUnderstandingService(Provider()).understand(sample_dataset())

    assert result["state"] == "COMPLETED"
    assert result["fields"][2]["name"] == "satis_tl"


def test_data_understanding_keeps_iso_date_evidence_when_model_calls_it_category():
    dataset = parse_csv("monthly.csv", b"ay,gelir\n2026-01-01,100\n2026-02-01,120\n", "ws_1")

    class Provider:
        def complete(self, _request):
            return LLMCompletionResponse(json.dumps({"fields": [
                {"name": "ay", "semantic_type": "category", "confidence": 88, "reason": "Ay bazli grup."},
                {"name": "gelir", "semantic_type": "metric", "confidence": 98, "reason": "Sayisal olcum."},
            ]}))

    result = DataUnderstandingService(Provider()).understand(dataset)

    assert result["state"] == "COMPLETED"
    assert result["profile"]["fields"][0]["observed_type"] == "date"
    assert result["fields"][0]["semantic_type"] == "date"


def test_data_understanding_falls_back_when_model_reason_contains_unexpected_script():
    class Provider:
        def complete(self, _request):
            return LLMCompletionResponse(json.dumps({"fields": [
                {"name": "customer_id", "semantic_type": "identifier", "confidence": 95, "reason": "Kimlik alanı."},
                {"name": "tarih", "semantic_type": "date", "confidence": 90, "reason": "Tarih alanı."},
                {"name": "satis_tl", "semantic_type": "metric", "confidence": 92, "reason": "Sayısal өлчüm."},
                {"name": "bolge", "semantic_type": "category", "confidence": 80, "reason": "Kırılım alanı."},
            ]}, ensure_ascii=False))

    result = DataUnderstandingService(Provider()).understand(sample_dataset())

    assert result["state"] == "FALLBACK"
    assert result["error_code"] == "LLM_OUTPUT_REJECTED"


def test_data_understanding_fallback_recognizes_turkish_month_column_name():
    dataset = parse_csv("monthly.csv", b"ay,gelir\n2026-01-01,100\n2026-02-01,120\n", "ws_1")

    result = DataUnderstandingService().understand(dataset)

    assert result["state"] == "FALLBACK"
    assert result["fields"][0]["semantic_type"] == "date"


def test_data_understanding_api_can_run_as_background_job():
    client = TestClient(app)
    workspace_id = str(uuid4())
    company = client.post(f"/api/workspaces/{workspace_id}/companies", json={"name": "Alan analizi"}).json()
    project = client.post(f"/api/workspaces/{workspace_id}/companies/{company['id']}/projects", json={"name": "Satış"}).json()
    dataset = client.post(
        f"/api/imports?workspace_id={workspace_id}&project_id={project['id']}",
        files={"file": ("sales.csv", b"customer_id,tarih,satis_tl,bolge\n1,01.08.2026,120,Ankara\n2,02.08.2026,150,Izmir\n", "text/csv")},
    ).json()["dataset"]

    started = client.post(f"/api/workspaces/{workspace_id}/projects/{project['id']}/datasets/{dataset['id']}/data-understanding/jobs")
    current = client.get(f"/api/workspaces/{workspace_id}/projects/{project['id']}/datasets/{dataset['id']}/data-understanding/jobs/{started.json()['id']}")

    assert started.status_code == 202
    assert started.json()["current_step"] == "data-understanding-planning"
    assert current.status_code == 200
    assert current.json()["state"] == "COMPLETED"
    assert current.json()["current_step"] == "data-understanding-complete"
    assert current.json()["result"]["state"] == "FALLBACK"
    assert {item["semantic_type"] for item in current.json()["result"]["fields"]} >= {"identifier", "date", "metric", "category"}


def test_failed_data_understanding_can_retry_from_scoped_input(monkeypatch):
    if main.PERSISTENT_COMPANY_PROJECTS is not None:
        pytest.skip("In-memory workflow contract test")
    storage = InMemoryObjectStorage()
    monkeypatch.setattr(main, "OBJECT_STORAGE", storage)
    client = TestClient(app)
    workspace_id = str(uuid4())
    company = client.post(f"/api/workspaces/{workspace_id}/companies", json={"name": "Veri anlama tekrar şirketi"}).json()
    project = client.post(f"/api/workspaces/{workspace_id}/companies/{company['id']}/projects", json={"name": "Satış"}).json()
    dataset = client.post(
        f"/api/imports?workspace_id={workspace_id}&project_id={project['id']}",
        files={"file": ("sales.csv", b"customer_id,tarih,satis_tl,bolge\n1,01.08.2026,120,Ankara\n", "text/csv")},
    ).json()["dataset"]
    original_save = main.save_data_understanding_result
    monkeypatch.setattr(main, "save_data_understanding_result", lambda *_: (_ for _ in ()).throw(ConnectionError("temporary")))

    started = client.post(f"/api/workspaces/{workspace_id}/projects/{project['id']}/datasets/{dataset['id']}/data-understanding/jobs")
    job_id = started.json()["id"]
    failed = client.get(f"/api/workspaces/{workspace_id}/projects/{project['id']}/datasets/{dataset['id']}/data-understanding/jobs/{job_id}")
    monkeypatch.setattr(main, "save_data_understanding_result", original_save)
    retried = client.post(f"/api/workspaces/{workspace_id}/projects/{project['id']}/jobs/{job_id}/retry")
    completed = client.get(f"/api/workspaces/{workspace_id}/projects/{project['id']}/datasets/{dataset['id']}/data-understanding/jobs/{job_id}")

    assert started.status_code == 202
    assert failed.json()["state"] == "FAILED"
    assert failed.json()["retryable"] is True
    assert retried.status_code == 202
    assert retried.json()["id"] == job_id
    assert retried.json()["retry_count"] == 1
    assert completed.json()["state"] == "COMPLETED"
    assert completed.json()["result"]["state"] == "FALLBACK"
    assert completed.json()["retryable"] is False


def test_data_understanding_retry_rejects_tampered_dataset_scope(monkeypatch):
    if main.PERSISTENT_COMPANY_PROJECTS is not None:
        pytest.skip("In-memory workflow contract test")
    storage = InMemoryObjectStorage()
    monkeypatch.setattr(main, "OBJECT_STORAGE", storage)
    client = TestClient(app)
    workspace_id = str(uuid4())
    company = client.post(f"/api/workspaces/{workspace_id}/companies", json={"name": "Veri anlama kapsam şirketi"}).json()
    project = client.post(f"/api/workspaces/{workspace_id}/companies/{company['id']}/projects", json={"name": "Satış"}).json()
    dataset = client.post(
        f"/api/imports?workspace_id={workspace_id}&project_id={project['id']}",
        files={"file": ("sales.csv", b"customer_id,satis_tl\n1,120\n", "text/csv")},
    ).json()["dataset"]
    monkeypatch.setattr(main, "save_data_understanding_result", lambda *_: (_ for _ in ()).throw(ConnectionError("temporary")))

    started = client.post(f"/api/workspaces/{workspace_id}/projects/{project['id']}/datasets/{dataset['id']}/data-understanding/jobs")
    job_id = started.json()["id"]
    envelope = json.loads(storage.get(job_input_ref(workspace_id, job_id)))
    envelope["payload"]["dataset_id"] = "another-dataset"
    storage.put(job_input_ref(workspace_id, job_id), json.dumps(envelope).encode("utf-8"))

    retried = client.post(f"/api/workspaces/{workspace_id}/projects/{project['id']}/jobs/{job_id}/retry")
    wrong_dataset = client.get(f"/api/workspaces/{workspace_id}/projects/{project['id']}/datasets/another-dataset/data-understanding/jobs/{job_id}")
    original_dataset = client.get(f"/api/workspaces/{workspace_id}/projects/{project['id']}/datasets/{dataset['id']}/data-understanding/jobs/{job_id}")

    assert retried.status_code == 409
    assert wrong_dataset.status_code == 404
    assert original_dataset.status_code == 404
