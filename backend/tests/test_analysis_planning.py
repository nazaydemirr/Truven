import json
from uuid import uuid4

import pytest
from fastapi import BackgroundTasks
from fastapi.testclient import TestClient

from app import main
from app.ai.contracts import LLMCompletionResponse
from app.main import app
from app.services.analysis_planning import AnalysisPlanningService
from app.services.data_engine import assess_quality, parse_csv
from app.services.job_inputs import job_input_ref, save_job_input
from app.services.storage import InMemoryObjectStorage
from app.worker.job_processing import AnalysisPlanProcessingHandler


def test_analysis_plan_worker_resolves_scoped_input_before_execution():
    calls = []

    class Projects:
        def project_id_for_job(self, job_id):
            assert job_id == "job_plan"
            return "project-1"

    handler = AnalysisPlanProcessingHandler(
        Projects(),
        lambda job, project_id: "dataset-1" if job.workspace_id == "workspace" and project_id == "project-1" else None,
        lambda *args: calls.append(args),
    )
    job = type("Job", (), {"id": "job_plan", "workspace_id": "workspace"})()

    handler(job)

    assert calls == [("workspace", "project-1", "dataset-1", job)]


def test_persistent_analysis_plan_dispatches_to_redis_without_api_background_task(monkeypatch):
    queued = []
    monkeypatch.setattr(main, "PERSISTENT_IMPORT_WORKFLOW", object())
    monkeypatch.setattr(main, "RedisJobQueue", lambda _url: type("Queue", (), {"enqueue": lambda self, job_id: queued.append(job_id)})())
    background_tasks = BackgroundTasks()
    workflows = main.WorkflowRepository()
    job = workflows.create_job("workspace", ["dataset-1"], current_step="analysis-plan-planning")

    main.dispatch_project_analysis_plan_job(background_tasks, "workspace", "project-1", "dataset-1", workflows, job)

    assert queued == [job.id]
    assert background_tasks.tasks == []


def test_persistent_analysis_plan_retry_returns_to_redis_queue(monkeypatch):
    storage = InMemoryObjectStorage()
    workflows = main.WorkflowRepository()
    job = workflows.create_job("workspace", ["dataset-1"], current_step="analysis-plan-profile")
    workflows.transition(job.id, "RUNNING")
    workflows.fail(job.id, "WORKFLOW_TIMEOUT")
    save_job_input(
        storage,
        workspace_id="workspace",
        project_id="project-1",
        job_id=job.id,
        job_type="analysis-plan",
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


def sales_dataset():
    dataset = parse_csv(
        "september-sales.csv",
        b"musteri_email,tarih,gelir,bolge,not\na@example.com,01.09.2026,120,Ankara,ilk\nb@example.com,02.09.2026,180,Izmir,tekrar\n",
        "ws_1",
    )
    assess_quality(dataset)
    return dataset


def test_analysis_planner_fallback_is_schema_specific_and_never_exposes_values_or_pii():
    result = AnalysisPlanningService().plan(sales_dataset(), "Eylul satislarini anlamak")

    assert result["state"] == "FALLBACK"
    assert {item["intent"] for item in result["intents"]} >= {"trend", "comparison", "forecast_eligibility"}
    serialized = json.dumps(result)
    assert "120" not in serialized
    assert "a@example.com" not in serialized
    assert all("musteri_email" not in item["fields"] for item in result["intents"])


def test_analysis_planner_accepts_only_valid_non_pii_tool_intents():
    class Provider:
        def complete(self, _request):
            return LLMCompletionResponse(json.dumps({"intents": [
                {"intent": "trend", "fields": ["tarih", "gelir"], "reason": "Gelirin zaman içindeki değişimini görün.", "priority": 2},
                {"intent": "quality", "fields": [], "reason": "Önce kaliteyi kontrol edin.", "priority": 1},
            ]}))

    result = AnalysisPlanningService(Provider()).plan(sales_dataset())

    assert result["state"] == "COMPLETED"
    assert [item["intent"] for item in result["intents"]] == ["quality", "trend", "forecast_eligibility", "qualitative"]


def test_analysis_planner_normalizes_extra_agent_fields_to_the_tool_schema():
    class Provider:
        def complete(self, _request):
            return LLMCompletionResponse(json.dumps({"intents": [
                {"intent": "trend", "fields": ["tarih", "gelir", "bolge"], "reason": "Zaman içindeki değişimi görün.", "priority": 1},
                {"intent": "comparison", "fields": ["gelir", "bolge", "not"], "reason": "Bölgeleri karşılaştırın.", "priority": 2},
                {"intent": "forecast_eligibility", "fields": ["tarih", "gelir", "bolge"], "reason": "Tahmin uygunluğunu kontrol edin.", "priority": 3},
            ]}))

    result = AnalysisPlanningService(Provider()).plan(sales_dataset())

    fields_by_intent = {item["intent"]: item["fields"] for item in result["intents"]}
    assert fields_by_intent["trend"] == ["tarih", "gelir"]
    assert fields_by_intent["comparison"] == ["bolge", "gelir"]
    assert fields_by_intent["forecast_eligibility"] == ["tarih", "gelir"]


def test_analysis_planner_rejects_pii_or_unknown_fields_and_uses_safe_fallback():
    class Provider:
        def complete(self, _request):
            return LLMCompletionResponse(json.dumps({"intents": [
                {"intent": "trend", "fields": ["musteri_email", "gelir"], "reason": "No", "priority": 1},
            ]}))

    result = AnalysisPlanningService(Provider()).plan(sales_dataset())

    assert result["state"] == "FALLBACK"
    assert result["error_code"] == "LLM_OUTPUT_REJECTED"


def test_analysis_planner_changes_plan_when_schema_has_only_text():
    dataset = parse_csv("notes.csv", b"not,durum\nolumlu,yeni\nolumsuz,acik\n", "ws_1")
    result = AnalysisPlanningService().plan(dataset)

    assert {item["intent"] for item in result["intents"]} == {"qualitative"}


def test_analysis_plan_endpoint_keeps_dataset_in_its_selected_project():
    client = TestClient(app)
    workspace_id = str(uuid4())
    company = client.post("/api/workspaces/{0}/companies".format(workspace_id), json={"name": "Planlama Testi"}).json()
    project = client.post(
        "/api/workspaces/{0}/companies/{1}/projects".format(workspace_id, company["id"]),
        json={"name": "Eylul", "objective": "Gelir degisimini anlamak"},
    ).json()
    imported = client.post(
        "/api/imports?workspace_id={0}&project_id={1}".format(workspace_id, project["id"]),
        files={"file": ("sales.csv", b"tarih,gelir,bolge\n01.09.2026,120,Ankara\n02.09.2026,180,Izmir\n", "text/csv")},
    ).json()["dataset"]

    response = client.post(
        "/api/workspaces/{0}/projects/{1}/datasets/{2}/analysis-plan".format(workspace_id, project["id"], imported["id"])
    )
    foreign = client.post(
        "/api/workspaces/{0}/projects/{1}/datasets/{2}/analysis-plan".format(uuid4(), project["id"], imported["id"])
    )

    assert response.status_code == 200
    assert response.json()["profile"]["row_count"] == 2
    assert any(item["intent"] == "trend" for item in response.json()["intents"])
    assert foreign.status_code == 404


def test_analysis_plan_job_returns_result_for_selected_dataset():
    client = TestClient(app)
    workspace_id = str(uuid4())
    company = client.post("/api/workspaces/{0}/companies".format(workspace_id), json={"name": "Planlama Testi"}).json()
    project = client.post(
        "/api/workspaces/{0}/companies/{1}/projects".format(workspace_id, company["id"]),
        json={"name": "Eylul", "objective": "Gelir degisimini anlamak"},
    ).json()
    imported = client.post(
        "/api/imports?workspace_id={0}&project_id={1}".format(workspace_id, project["id"]),
        files={"file": ("sales.csv", b"tarih,gelir,bolge\n01.09.2026,120,Ankara\n02.09.2026,180,Izmir\n", "text/csv")},
    ).json()["dataset"]

    started = client.post(
        "/api/workspaces/{0}/projects/{1}/datasets/{2}/analysis-plan/jobs".format(workspace_id, project["id"], imported["id"])
    )
    current = client.get(
        "/api/workspaces/{0}/projects/{1}/datasets/{2}/analysis-plan/jobs/{3}".format(workspace_id, project["id"], imported["id"], started.json()["id"])
    )

    assert started.status_code == 202
    assert started.json()["current_step"] == "analysis-plan-planning"
    assert current.status_code == 200
    assert current.json()["current_step"] == "analysis-plan-complete"
    assert current.json()["result"]["profile"]["row_count"] == 2
    assert any(item["intent"] == "trend" for item in current.json()["result"]["intents"])


def test_failed_analysis_plan_can_retry_from_scoped_input(monkeypatch):
    if main.PERSISTENT_COMPANY_PROJECTS is not None:
        pytest.skip("In-memory workflow contract test")
    storage = InMemoryObjectStorage()
    monkeypatch.setattr(main, "OBJECT_STORAGE", storage)
    client = TestClient(app)
    workspace_id = str(uuid4())
    company = client.post(f"/api/workspaces/{workspace_id}/companies", json={"name": "Plan tekrar şirketi"}).json()
    project = client.post(
        f"/api/workspaces/{workspace_id}/companies/{company['id']}/projects",
        json={"name": "Ekim", "objective": "Gelir değişimini anlamak"},
    ).json()
    dataset = client.post(
        f"/api/imports?workspace_id={workspace_id}&project_id={project['id']}",
        files={"file": ("sales.csv", b"tarih,gelir,bolge\n01.10.2026,120,Ankara\n", "text/csv")},
    ).json()["dataset"]
    original_save = main.save_analysis_plan_result
    monkeypatch.setattr(main, "save_analysis_plan_result", lambda *_: (_ for _ in ()).throw(ConnectionError("temporary")))

    started = client.post(f"/api/workspaces/{workspace_id}/projects/{project['id']}/datasets/{dataset['id']}/analysis-plan/jobs")
    job_id = started.json()["id"]
    failed = client.get(f"/api/workspaces/{workspace_id}/projects/{project['id']}/datasets/{dataset['id']}/analysis-plan/jobs/{job_id}")
    monkeypatch.setattr(main, "save_analysis_plan_result", original_save)
    retried = client.post(f"/api/workspaces/{workspace_id}/projects/{project['id']}/jobs/{job_id}/retry")
    completed = client.get(f"/api/workspaces/{workspace_id}/projects/{project['id']}/datasets/{dataset['id']}/analysis-plan/jobs/{job_id}")

    assert started.status_code == 202
    assert failed.json()["state"] == "FAILED"
    assert failed.json()["retryable"] is True
    assert retried.status_code == 202
    assert retried.json()["id"] == job_id
    assert retried.json()["retry_count"] == 1
    assert completed.json()["state"] == "COMPLETED"
    assert completed.json()["result"]["profile"]["row_count"] == 1
    assert completed.json()["retryable"] is False


def test_analysis_plan_retry_rejects_tampered_dataset_scope(monkeypatch):
    if main.PERSISTENT_COMPANY_PROJECTS is not None:
        pytest.skip("In-memory workflow contract test")
    storage = InMemoryObjectStorage()
    monkeypatch.setattr(main, "OBJECT_STORAGE", storage)
    client = TestClient(app)
    workspace_id = str(uuid4())
    company = client.post(f"/api/workspaces/{workspace_id}/companies", json={"name": "Plan kapsam şirketi"}).json()
    project = client.post(f"/api/workspaces/{workspace_id}/companies/{company['id']}/projects", json={"name": "Ekim"}).json()
    dataset = client.post(
        f"/api/imports?workspace_id={workspace_id}&project_id={project['id']}",
        files={"file": ("sales.csv", b"tarih,gelir\n01.10.2026,120\n", "text/csv")},
    ).json()["dataset"]
    other_dataset = client.post(
        f"/api/imports?workspace_id={workspace_id}&project_id={project['id']}",
        files={"file": ("costs.csv", b"tarih,maliyet\n01.10.2026,80\n", "text/csv")},
    ).json()["dataset"]
    monkeypatch.setattr(main, "save_analysis_plan_result", lambda *_: (_ for _ in ()).throw(ConnectionError("temporary")))

    started = client.post(f"/api/workspaces/{workspace_id}/projects/{project['id']}/datasets/{dataset['id']}/analysis-plan/jobs")
    job_id = started.json()["id"]
    envelope = json.loads(storage.get(job_input_ref(workspace_id, job_id)))
    envelope["payload"]["dataset_id"] = other_dataset["id"]
    storage.put(job_input_ref(workspace_id, job_id), json.dumps(envelope).encode("utf-8"))

    retried = client.post(f"/api/workspaces/{workspace_id}/projects/{project['id']}/jobs/{job_id}/retry")
    wrong_dataset = client.get(f"/api/workspaces/{workspace_id}/projects/{project['id']}/datasets/{other_dataset['id']}/analysis-plan/jobs/{job_id}")
    original_dataset = client.get(f"/api/workspaces/{workspace_id}/projects/{project['id']}/datasets/{dataset['id']}/analysis-plan/jobs/{job_id}")

    assert retried.status_code == 409
    assert wrong_dataset.status_code == 404
    assert original_dataset.status_code == 404
