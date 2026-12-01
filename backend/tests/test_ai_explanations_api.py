from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from fastapi import BackgroundTasks, HTTPException

import app.main as main_module
from app.config import LLMSettings
from app.services.storage import InMemoryObjectStorage
from app.services.job_inputs import save_job_input
from app.worker.job_processing import AIExplanationProcessingHandler


def test_ai_explanation_worker_resolves_scoped_insight_before_execution():
    calls = []

    class Projects:
        def project_id_for_job(self, job_id):
            assert job_id == "job_explanation"
            return "project-1"

    handler = AIExplanationProcessingHandler(
        Projects(),
        lambda job, project_id: "insight-1" if job.workspace_id == "workspace" and project_id == "project-1" else None,
        lambda *args: calls.append(args),
    )
    job = type("Job", (), {"id": "job_explanation", "workspace_id": "workspace"})()

    handler(job)

    assert calls == [("workspace", "project-1", "insight-1", job)]


def test_persistent_ai_explanation_dispatches_to_redis_without_api_background_task(monkeypatch):
    queued = []
    monkeypatch.setattr(main_module, "PERSISTENT_IMPORT_WORKFLOW", object())
    monkeypatch.setattr(main_module, "RedisJobQueue", lambda _url: type("Queue", (), {"enqueue": lambda self, job_id: queued.append(job_id)})())
    background_tasks = BackgroundTasks()
    workflows = main_module.WorkflowRepository()
    job = workflows.create_job("workspace", ["insight-1"], current_step="ai-explanation-planning")

    main_module.dispatch_ai_explanation_job(
        background_tasks, "workspace", "project-1", "insight-1", workflows, job
    )

    assert queued == [job.id]
    assert background_tasks.tasks == []


def test_persistent_ai_explanation_retry_returns_to_redis_queue(monkeypatch):
    storage = InMemoryObjectStorage()
    workflows = main_module.WorkflowRepository()
    job = workflows.create_job("workspace", ["insight-1"], current_step="ai-explanation-generating")
    workflows.transition(job.id, "RUNNING")
    workflows.fail(job.id, "WORKFLOW_TIMEOUT")
    save_job_input(
        storage,
        workspace_id="workspace",
        project_id="project-1",
        job_id=job.id,
        job_type="ai-explanation",
        payload={"insight_id": "insight-1"},
    )
    queued = []

    class Projects:
        def get_project(self, _workspace_id, _project_id):
            return {"id": "project-1"}

    monkeypatch.setattr(main_module, "OBJECT_STORAGE", storage)
    monkeypatch.setattr(main_module, "REVIEW_WORKFLOWS", workflows)
    monkeypatch.setattr(main_module, "PERSISTENT_IMPORT_WORKFLOW", object())
    monkeypatch.setattr(main_module, "company_project_repository", lambda: Projects())
    monkeypatch.setattr(main_module, "project_workflow_jobs", lambda *_: [workflows.get(job.id)])
    monkeypatch.setattr(main_module, "resolve_project_insight_for_ai", lambda *_: (object(), False))
    monkeypatch.setattr(main_module, "RedisJobQueue", lambda _url: type("Queue", (), {"enqueue": lambda self, job_id: queued.append(job_id)})())

    response = TestClient(main_module.app).post(
        "/api/workspaces/workspace/projects/project-1/jobs/{0}/retry".format(job.id)
    )

    assert response.status_code == 202
    assert response.json()["state"] == "QUEUED"
    assert response.json()["retry_count"] == 1
    assert queued == [job.id]


def test_ai_explanation_worker_reuses_a_saved_result_after_process_recovery(monkeypatch):
    storage = InMemoryObjectStorage()
    workflows = main_module.WorkflowRepository()
    job = workflows.create_job("workspace", ["insight-1"], current_step="ai-explanation-generating")
    expected = {"id": "explanation-1", "state": "completed", "content": {"summary": "Hazır açıklama"}}
    monkeypatch.setattr(main_module, "OBJECT_STORAGE", storage)
    main_module.save_ai_explanation_result("workspace", job.id, expected)
    monkeypatch.setattr(
        main_module,
        "build_ai_explanation",
        lambda *_: (_ for _ in ()).throw(AssertionError("saved result must be reused")),
    )

    result = main_module.perform_ai_explanation_job(
        "workspace", "project-1", "insight-1", workflows, job
    )

    assert result == expected
    assert workflows.get(job.id).current_step == "ai-explanation-complete"


def test_ai_explanation_endpoint_returns_unavailable_without_llm_configuration(monkeypatch):
    monkeypatch.setattr(main_module, "SETTINGS", main_module.SETTINGS.__class__(**{**main_module.SETTINGS.__dict__, "llm": LLMSettings("nvidia", None, "https://example.invalid/v1", None, 45, 900)}))
    client = TestClient(main_module.app)
    workspace_id = str(uuid4())
    company = client.post(f"/api/workspaces/{workspace_id}/companies", json={"name": "AI şirketi"}).json()
    project = client.post(f"/api/workspaces/{workspace_id}/companies/{company['id']}/projects", json={"name": "Ağustos"}).json()
    dataset_id = client.post(f"/api/imports?workspace_id={workspace_id}&project_id={project['id']}", files={"file": ("sales.csv", b"sales\n55\n", "text/csv")}).json()["dataset"]["id"]
    insight = main_module.project_insight_repository().publish(
        workspace_id,
        project["id"],
        dataset_id,
        {
            "status": "VERIFIED",
            "title": "Sales için doğrulanmış özet",
            "summary": "10 kayıt üzerinde ortalama 55 hesaplandı.",
            "confidence": {"score": 90, "label": "Çok yüksek"},
            "evidence": {"summary": {"metric": "Sales", "average": 55, "sample": 10}, "limitations": ["Fiyat verisi dahil edilmedi."], "trace": {"dataset_version": "dsv_1", "filters": [], "tool": "mean.v1"}},
        },
    )

    response = client.post(f"/api/workspaces/{workspace_id}/projects/{project['id']}/insights/{insight.id}/ai-explanations")

    assert response.status_code == 200
    assert response.json()["state"] == "unavailable"
    assert response.json()["error_code"] == "LLM_NOT_CONFIGURED"


def test_ai_explanation_endpoint_cannot_access_another_projects_insight():
    client = TestClient(main_module.app)
    workspace_id = str(uuid4())
    company = client.post(f"/api/workspaces/{workspace_id}/companies", json={"name": "İzolasyon şirketi"}).json()
    august = client.post(f"/api/workspaces/{workspace_id}/companies/{company['id']}/projects", json={"name": "Ağustos"}).json()
    july = client.post(f"/api/workspaces/{workspace_id}/companies/{company['id']}/projects", json={"name": "Temmuz"}).json()
    dataset_id = client.post(f"/api/imports?workspace_id={workspace_id}&project_id={july['id']}", files={"file": ("sales.csv", b"sales\n55\n", "text/csv")}).json()["dataset"]["id"]
    insight = main_module.project_insight_repository().publish(
        workspace_id, july["id"], dataset_id,
        {"status": "VERIFIED", "title": "Sales için doğrulanmış özet", "summary": "10 kayıt üzerinde ortalama 55 hesaplandı.", "confidence": {"score": 90, "label": "Çok yüksek"}, "evidence": {"summary": {"metric": "Sales", "average": 55, "sample": 10}, "limitations": ["Fiyat verisi dahil edilmedi."], "trace": {"dataset_version": "dsv_1", "filters": [], "tool": "mean.v1"}}},
    )

    response = client.post(f"/api/workspaces/{workspace_id}/projects/{august['id']}/insights/{insight.id}/ai-explanations")

    assert response.status_code == 404
    assert response.json()["detail"] == "Seçili içgörünün kanıtı bu projede bulunamadı. İçgörüleri yenileyip yeniden deneyin."


def test_ai_explanation_handles_a_computed_project_finding_without_a_database_insight(monkeypatch):
    monkeypatch.setattr(main_module, "SETTINGS", main_module.SETTINGS.__class__(**{**main_module.SETTINGS.__dict__, "llm": LLMSettings("nvidia", None, "https://example.invalid/v1", None, 45, 900)}))
    client = TestClient(main_module.app)
    workspace_id = str(uuid4())
    company = client.post(f"/api/workspaces/{workspace_id}/companies", json={"name": "Hesaplanmış açıklama şirketi"}).json()
    project = client.post(f"/api/workspaces/{workspace_id}/companies/{company['id']}/projects", json={"name": "Eylül"}).json()
    computed_id = "project-insight-feedback-explanation"
    computed_record = {
        "id": computed_id,
        "dataset_id": "source_1",
        "created_at": "2026-09-02T00:00:00+00:00",
        "source": {"type": "PROJECT_INSIGHT"},
        "result": {
            "status": "VERIFIED",
            "title": "Yorumlar öncelikli ele alınmalı",
            "summary": "Doğrulanmış geri bildirim bulgusu.",
            "confidence": {"score": 86, "label": "Güçlü"},
            "evidence": {
                "summary": {"kind": "text_feedback", "sample": 12, "count": 3, "keywords": ["gecikme"]},
                "limitations": ["Bulgu yalnız seçili proje kayıtlarıyla sınırlıdır."],
                "trace": {"source_names": ["yorumlar.csv"], "tool": "universal-insights.v1"},
            },
        },
    }
    monkeypatch.setattr(main_module, "project_insight_workspace_overview", lambda *_: {"items": [computed_record]})

    response = client.post(f"/api/workspaces/{workspace_id}/projects/{project['id']}/insights/{computed_id}/ai-explanations")

    assert response.status_code == 200
    assert response.json()["id"] == f"aiexp_virtual_{computed_id}"
    assert response.json()["state"] == "unavailable"


def test_ai_explanation_can_run_as_a_project_scoped_background_job(monkeypatch):
    monkeypatch.setattr(main_module, "SETTINGS", main_module.SETTINGS.__class__(**{**main_module.SETTINGS.__dict__, "llm": LLMSettings("nvidia", None, "https://example.invalid/v1", None, 45, 900)}))
    client = TestClient(main_module.app)
    workspace_id = str(uuid4())
    company = client.post(f"/api/workspaces/{workspace_id}/companies", json={"name": "Asenkron açıklama şirketi"}).json()
    project = client.post(f"/api/workspaces/{workspace_id}/companies/{company['id']}/projects", json={"name": "Ekim"}).json()
    dataset_id = client.post(f"/api/imports?workspace_id={workspace_id}&project_id={project['id']}", files={"file": ("sales.csv", b"sales\n55\n", "text/csv")}).json()["dataset"]["id"]
    insight = main_module.project_insight_repository().publish(
        workspace_id,
        project["id"],
        dataset_id,
        {
            "status": "VERIFIED",
            "title": "Sales için doğrulanmış özet",
            "summary": "10 kayıt üzerinde ortalama 55 hesaplandı.",
            "confidence": {"score": 90, "label": "Çok yüksek"},
            "evidence": {"summary": {"metric": "Sales", "average": 55, "sample": 10}, "limitations": ["Fiyat verisi dahil edilmedi."], "trace": {"dataset_version": "dsv_1", "filters": [], "tool": "mean.v1"}},
        },
    )

    started = client.post(f"/api/workspaces/{workspace_id}/projects/{project['id']}/insights/{insight.id}/ai-explanations/jobs")
    assert started.status_code == 202
    job_id = started.json()["id"]

    result = client.get(f"/api/workspaces/{workspace_id}/projects/{project['id']}/insights/{insight.id}/ai-explanations/jobs/{job_id}")
    foreign = client.get(f"/api/workspaces/{workspace_id}/projects/{uuid4()}/insights/{insight.id}/ai-explanations/jobs/{job_id}")
    wrong_insight = client.get(f"/api/workspaces/{workspace_id}/projects/{project['id']}/insights/{uuid4()}/ai-explanations/jobs/{job_id}")

    assert result.status_code == 200
    assert result.json()["state"] == "COMPLETED"
    assert result.json()["current_step"] == "ai-explanation-complete"
    assert result.json()["result"]["state"] == "unavailable"
    assert result.json()["result"]["error_code"] == "LLM_NOT_CONFIGURED"
    assert foreign.status_code == 404
    assert wrong_insight.status_code == 404


def test_failed_ai_explanation_job_can_retry_from_its_scoped_input(monkeypatch):
    if main_module.PERSISTENT_COMPANY_PROJECTS is not None:
        pytest.skip("In-memory workflow contract test")
    monkeypatch.setattr(main_module, "OBJECT_STORAGE", InMemoryObjectStorage())
    client = TestClient(main_module.app)
    workspace_id = str(uuid4())
    company = client.post(f"/api/workspaces/{workspace_id}/companies", json={"name": "Tekrar şirketi"}).json()
    project = client.post(f"/api/workspaces/{workspace_id}/companies/{company['id']}/projects", json={"name": "Kasım"}).json()
    dataset_id = client.post(
        f"/api/imports?workspace_id={workspace_id}&project_id={project['id']}",
        files={"file": ("sales.csv", b"sales\n55\n", "text/csv")},
    ).json()["dataset"]["id"]
    insight = main_module.project_insight_repository().publish(
        workspace_id,
        project["id"],
        dataset_id,
        {
            "status": "VERIFIED",
            "title": "Sales için doğrulanmış özet",
            "summary": "Bir kayıt üzerinde 55 hesaplandı.",
            "confidence": {"score": 90, "label": "Çok yüksek"},
            "evidence": {"summary": {"metric": "Sales", "average": 55, "sample": 1}, "limitations": [], "trace": {"dataset_version": "dsv_1", "filters": [], "tool": "mean.v1"}},
        },
    )
    original = main_module.build_ai_explanation
    monkeypatch.setattr(main_module, "build_ai_explanation", lambda *_: (_ for _ in ()).throw(HTTPException(503, "temporary")))

    started = client.post(f"/api/workspaces/{workspace_id}/projects/{project['id']}/insights/{insight.id}/ai-explanations/jobs")
    job_id = started.json()["id"]
    failed = client.get(f"/api/workspaces/{workspace_id}/projects/{project['id']}/insights/{insight.id}/ai-explanations/jobs/{job_id}")
    monkeypatch.setattr(main_module, "build_ai_explanation", original)
    retried = client.post(f"/api/workspaces/{workspace_id}/projects/{project['id']}/jobs/{job_id}/retry")
    completed = client.get(f"/api/workspaces/{workspace_id}/projects/{project['id']}/insights/{insight.id}/ai-explanations/jobs/{job_id}")

    assert started.status_code == 202
    assert failed.json()["state"] == "FAILED"
    assert failed.json()["retryable"] is True
    assert retried.status_code == 202
    assert retried.json()["id"] == job_id
    assert retried.json()["retry_count"] == 1
    assert completed.json()["state"] == "COMPLETED"
    assert completed.json()["retryable"] is False


def test_ai_explanation_job_fails_closed_when_its_input_cannot_be_stored(monkeypatch):
    if main_module.PERSISTENT_COMPANY_PROJECTS is not None:
        pytest.skip("In-memory workflow contract test")
    client = TestClient(main_module.app)
    workspace_id = str(uuid4())
    company = client.post(f"/api/workspaces/{workspace_id}/companies", json={"name": "Storage şirketi"}).json()
    project = client.post(f"/api/workspaces/{workspace_id}/companies/{company['id']}/projects", json={"name": "Aralık"}).json()
    dataset_id = client.post(
        f"/api/imports?workspace_id={workspace_id}&project_id={project['id']}",
        files={"file": ("sales.csv", b"sales\n55\n", "text/csv")},
    ).json()["dataset"]["id"]
    insight = main_module.project_insight_repository().publish(
        workspace_id,
        project["id"],
        dataset_id,
        {
            "status": "VERIFIED",
            "title": "Sales için doğrulanmış özet",
            "summary": "Bir kayıt üzerinde 55 hesaplandı.",
            "confidence": {"score": 90, "label": "Çok yüksek"},
            "evidence": {"summary": {"metric": "Sales", "average": 55, "sample": 1}, "limitations": [], "trace": {"dataset_version": "dsv_1", "filters": [], "tool": "mean.v1"}},
        },
    )

    class FailingStorage:
        def put(self, *_):
            raise ConnectionError("storage unavailable")

        def get(self, *_):
            raise KeyError("missing")

    monkeypatch.setattr(main_module, "OBJECT_STORAGE", FailingStorage())

    response = client.post(f"/api/workspaces/{workspace_id}/projects/{project['id']}/insights/{insight.id}/ai-explanations/jobs")
    jobs = client.get(f"/api/workspaces/{workspace_id}/projects/{project['id']}/jobs").json()["items"]

    assert response.status_code == 503
    failed = next(item for item in jobs if item["current_step"] == "ai-explanation-planning")
    assert failed["state"] == "FAILED"
    assert failed["retryable"] is False
