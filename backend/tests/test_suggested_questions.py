import json
from uuid import uuid4

import pytest
from fastapi import BackgroundTasks
from fastapi.testclient import TestClient

from app import main
from app.ai.contracts import LLMCompletionResponse
from app.main import app
from app.services.job_inputs import job_input_ref, save_job_input
from app.services.storage import InMemoryObjectStorage
from app.services.suggested_questions import suggest_questions
from app.worker.job_processing import SuggestedQuestionsProcessingHandler


def test_suggested_questions_worker_resolves_verified_analysis_scope_before_execution():
    calls = []

    class Projects:
        def project_id_for_job(self, job_id):
            assert job_id == "job_questions"
            return "project-1"

    handler = SuggestedQuestionsProcessingHandler(
        Projects(),
        lambda job, project_id: "analysis-1" if job.workspace_id == "workspace" and project_id == "project-1" else None,
        lambda *args: calls.append(args),
    )
    job = type("Job", (), {"id": "job_questions", "workspace_id": "workspace"})()

    handler(job)

    assert calls == [("workspace", "project-1", "analysis-1", job)]


def test_persistent_suggested_questions_dispatches_to_redis_without_api_background_task(monkeypatch):
    queued = []
    monkeypatch.setattr(main, "PERSISTENT_IMPORT_WORKFLOW", object())
    monkeypatch.setattr(main, "RedisJobQueue", lambda _url: type("Queue", (), {"enqueue": lambda self, job_id: queued.append(job_id)})())
    background_tasks = BackgroundTasks()
    workflows = main.WorkflowRepository()
    job = workflows.create_job("workspace", ["analysis-1"], current_step="suggested-questions-planning")

    main.dispatch_agentic_suggested_questions_job(
        background_tasks, "workspace", "project-1", "analysis-1", workflows, job
    )

    assert queued == [job.id]
    assert background_tasks.tasks == []


def test_persistent_suggested_questions_retry_returns_to_redis_queue(monkeypatch):
    storage = InMemoryObjectStorage()
    workflows = main.WorkflowRepository()
    job = workflows.create_job("workspace", ["analysis-1"], current_step="suggested-questions-generating")
    workflows.transition(job.id, "RUNNING")
    workflows.fail(job.id, "WORKFLOW_TIMEOUT")
    save_job_input(
        storage,
        workspace_id="workspace",
        project_id="project-1",
        job_id=job.id,
        job_type="suggested-questions",
        payload={"analysis_job_id": "analysis-1"},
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
    monkeypatch.setattr(main, "agentic_runs_for_job", lambda *_: ("dataset-1", []))
    monkeypatch.setattr(main, "RedisJobQueue", lambda _url: type("Queue", (), {"enqueue": lambda self, job_id: queued.append(job_id)})())

    response = TestClient(app).post("/api/workspaces/workspace/projects/project-1/jobs/{0}/retry".format(job.id))

    assert response.status_code == 202
    assert response.json()["state"] == "QUEUED"
    assert response.json()["retry_count"] == 1
    assert queued == [job.id]


def draft():
    return {"title": "Zaman içindeki değişim", "evidence": {"summary": {"sample": 15}, "trace": {"tool": "trend.v1"}}}


def test_suggested_questions_fallback_is_beginner_friendly_and_safe():
    result = suggest_questions(draft())
    assert result["state"] == "FALLBACK"
    assert len(result["questions"]) >= 3
    assert all("@" not in question for question in result["questions"])


def test_suggested_questions_accepts_valid_ai_questions():
    class Provider:
        def complete(self, _request):
            return LLMCompletionResponse(json.dumps({"questions": ["Bu değişim hangi dönemde daha belirgin?", "Bu sonucu hangi kırılımlar etkiliyor?", "Kontrol için hangi ek veriye ihtiyacım var?"]}))
    result = suggest_questions(draft(), Provider())
    assert result["state"] == "COMPLETED"
    assert len(result["questions"]) == 3


def test_suggested_question_endpoint_is_limited_to_the_selected_project_analysis():
    client = TestClient(app)
    workspace_id = str(uuid4())
    company = client.post("/api/workspaces/{0}/companies".format(workspace_id), json={"name": "Soru Testi"}).json()
    project = client.post("/api/workspaces/{0}/companies/{1}/projects".format(workspace_id, company["id"]), json={"name": "Eylul"}).json()
    dataset = client.post(
        "/api/imports?workspace_id={0}&project_id={1}".format(workspace_id, project["id"]),
        files={"file": ("sales.csv", b"tarih,gelir,bolge\n01.09.2026,100,Ankara\n02.09.2026,140,Ankara\n03.09.2026,180,Izmir\n", "text/csv")},
    ).json()["dataset"]
    analysis = client.post("/api/workspaces/{0}/projects/{1}/datasets/{2}/analysis/agentic".format(workspace_id, project["id"], dataset["id"])).json()

    response = client.post("/api/workspaces/{0}/projects/{1}/analysis/{2}/suggested-questions".format(workspace_id, project["id"], analysis["job_id"]))
    foreign = client.post("/api/workspaces/{0}/projects/{1}/analysis/{2}/suggested-questions".format(workspace_id, uuid4(), analysis["job_id"]))

    assert response.status_code == 200
    assert len(response.json()["questions"]) >= 3
    assert foreign.status_code == 404


def test_suggested_questions_can_run_as_a_project_scoped_background_job():
    client = TestClient(app)
    workspace_id = str(uuid4())
    company = client.post("/api/workspaces/{0}/companies".format(workspace_id), json={"name": "Asenkron Soru Testi"}).json()
    project = client.post("/api/workspaces/{0}/companies/{1}/projects".format(workspace_id, company["id"]), json={"name": "Ekim"}).json()
    dataset = client.post(
        "/api/imports?workspace_id={0}&project_id={1}".format(workspace_id, project["id"]),
        files={"file": ("sales.csv", b"tarih,gelir,bolge\n01.10.2026,100,Ankara\n02.10.2026,140,Ankara\n03.10.2026,180,Izmir\n", "text/csv")},
    ).json()["dataset"]
    analysis = client.post("/api/workspaces/{0}/projects/{1}/datasets/{2}/analysis/agentic".format(workspace_id, project["id"], dataset["id"])).json()

    started = client.post("/api/workspaces/{0}/projects/{1}/analysis/{2}/suggested-questions/jobs".format(workspace_id, project["id"], analysis["job_id"]))
    assert started.status_code == 202
    job_id = started.json()["id"]

    result = client.get("/api/workspaces/{0}/projects/{1}/analysis/{2}/suggested-questions/jobs/{3}".format(workspace_id, project["id"], analysis["job_id"], job_id))
    foreign = client.get("/api/workspaces/{0}/projects/{1}/analysis/{2}/suggested-questions/jobs/{3}".format(workspace_id, uuid4(), analysis["job_id"], job_id))

    assert result.status_code == 200
    assert result.json()["state"] == "COMPLETED"
    assert result.json()["current_step"] == "suggested-questions-complete"
    assert len(result.json()["result"]["questions"]) >= 3
    assert foreign.status_code == 404


def test_failed_suggested_questions_job_retries_from_persisted_analysis_scope(monkeypatch):
    if main.PERSISTENT_COMPANY_PROJECTS is not None:
        pytest.skip("In-memory workflow contract test")
    storage = InMemoryObjectStorage()
    monkeypatch.setattr(main, "OBJECT_STORAGE", storage)
    original_save = main.save_suggested_questions_result
    monkeypatch.setattr(main, "save_suggested_questions_result", lambda *_: (_ for _ in ()).throw(ConnectionError("temporary")))
    client = TestClient(app)
    workspace_id = str(uuid4())
    company = client.post(f"/api/workspaces/{workspace_id}/companies", json={"name": "Soru tekrar şirketi"}).json()
    project = client.post(f"/api/workspaces/{workspace_id}/companies/{company['id']}/projects", json={"name": "Ekim"}).json()
    dataset = client.post(
        f"/api/imports?workspace_id={workspace_id}&project_id={project['id']}",
        files={"file": ("sales.csv", b"tarih,gelir\n01.10.2026,100\n02.10.2026,140\n", "text/csv")},
    ).json()["dataset"]
    analysis = client.post(f"/api/workspaces/{workspace_id}/projects/{project['id']}/datasets/{dataset['id']}/analysis/agentic").json()

    started = client.post(f"/api/workspaces/{workspace_id}/projects/{project['id']}/analysis/{analysis['job_id']}/suggested-questions/jobs")
    job_id = started.json()["id"]
    envelope = json.loads(storage.get(job_input_ref(workspace_id, job_id)))
    failed = client.get(f"/api/workspaces/{workspace_id}/projects/{project['id']}/analysis/{analysis['job_id']}/suggested-questions/jobs/{job_id}")
    monkeypatch.setattr(main, "save_suggested_questions_result", original_save)
    retried = client.post(f"/api/workspaces/{workspace_id}/projects/{project['id']}/jobs/{job_id}/retry")
    completed = client.get(f"/api/workspaces/{workspace_id}/projects/{project['id']}/analysis/{analysis['job_id']}/suggested-questions/jobs/{job_id}")

    assert started.status_code == 202
    assert envelope["payload"] == {"analysis_job_id": analysis["job_id"]}
    assert failed.json()["state"] == "FAILED"
    assert failed.json()["retryable"] is True
    assert retried.status_code == 202
    assert retried.json()["id"] == job_id
    assert retried.json()["retry_count"] == 1
    assert completed.json()["state"] == "COMPLETED"
    assert len(completed.json()["result"]["questions"]) >= 3
    assert completed.json()["retryable"] is False


def test_suggested_questions_retry_rejects_tampered_analysis_scope(monkeypatch):
    if main.PERSISTENT_COMPANY_PROJECTS is not None:
        pytest.skip("In-memory workflow contract test")
    storage = InMemoryObjectStorage()
    monkeypatch.setattr(main, "OBJECT_STORAGE", storage)
    monkeypatch.setattr(main, "save_suggested_questions_result", lambda *_: (_ for _ in ()).throw(ConnectionError("temporary")))
    client = TestClient(app)
    workspace_id = str(uuid4())
    company = client.post(f"/api/workspaces/{workspace_id}/companies", json={"name": "Soru kapsam şirketi"}).json()
    project = client.post(f"/api/workspaces/{workspace_id}/companies/{company['id']}/projects", json={"name": "Ekim"}).json()
    dataset = client.post(
        f"/api/imports?workspace_id={workspace_id}&project_id={project['id']}",
        files={"file": ("sales.csv", b"tarih,gelir\n01.10.2026,100\n02.10.2026,140\n", "text/csv")},
    ).json()["dataset"]
    analysis = client.post(f"/api/workspaces/{workspace_id}/projects/{project['id']}/datasets/{dataset['id']}/analysis/agentic").json()
    other_analysis = client.post(f"/api/workspaces/{workspace_id}/projects/{project['id']}/datasets/{dataset['id']}/analysis/agentic").json()

    started = client.post(f"/api/workspaces/{workspace_id}/projects/{project['id']}/analysis/{analysis['job_id']}/suggested-questions/jobs")
    job_id = started.json()["id"]
    ref = job_input_ref(workspace_id, job_id)
    envelope = json.loads(storage.get(ref))
    envelope["payload"]["analysis_job_id"] = other_analysis["job_id"]
    storage.put(ref, json.dumps(envelope).encode("utf-8"))

    retried = client.post(f"/api/workspaces/{workspace_id}/projects/{project['id']}/jobs/{job_id}/retry")
    original = client.get(f"/api/workspaces/{workspace_id}/projects/{project['id']}/analysis/{analysis['job_id']}/suggested-questions/jobs/{job_id}")
    other = client.get(f"/api/workspaces/{workspace_id}/projects/{project['id']}/analysis/{other_analysis['job_id']}/suggested-questions/jobs/{job_id}")

    assert retried.status_code == 409
    assert original.status_code == 404
    assert other.status_code == 404
