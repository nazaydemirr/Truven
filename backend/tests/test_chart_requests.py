import json
from uuid import uuid4

import pytest
from fastapi import BackgroundTasks
from fastapi.testclient import TestClient

from app import main
from app.ai.contracts import LLMCompletionResponse
from app.main import app
from app.services.chart_requests import request_chart_view
from app.services.data_engine import parse_csv
from app.services.job_inputs import job_input_ref, save_job_input
from app.services.storage import InMemoryObjectStorage
from app.worker.job_processing import ChartRequestProcessingHandler


def test_chart_request_worker_resolves_verified_analysis_and_request_before_execution():
    calls = []

    class Projects:
        def project_id_for_job(self, job_id):
            assert job_id == "job_chart"
            return "project-1"

    handler = ChartRequestProcessingHandler(
        Projects(),
        lambda job, project_id: ("analysis-1", "Geliri grafikle göster") if job.workspace_id == "workspace" and project_id == "project-1" else None,
        lambda *args: calls.append(args),
    )
    job = type("Job", (), {"id": "job_chart", "workspace_id": "workspace"})()

    handler(job)

    assert calls == [("workspace", "project-1", "analysis-1", "Geliri grafikle göster", job)]


def test_persistent_chart_request_dispatches_to_redis_without_api_background_task(monkeypatch):
    queued = []
    monkeypatch.setattr(main, "PERSISTENT_IMPORT_WORKFLOW", object())
    monkeypatch.setattr(main, "RedisJobQueue", lambda _url: type("Queue", (), {"enqueue": lambda self, job_id: queued.append(job_id)})())
    background_tasks = BackgroundTasks()
    workflows = main.WorkflowRepository()
    job = workflows.create_job("workspace", ["analysis-1"], current_step="chart-request-planning")

    main.dispatch_agentic_chart_request_job(
        background_tasks, "workspace", "project-1", "analysis-1", "Geliri grafikle göster", workflows, job
    )

    assert queued == [job.id]
    assert background_tasks.tasks == []


def test_persistent_chart_request_retry_returns_to_redis_queue(monkeypatch):
    storage = InMemoryObjectStorage()
    workflows = main.WorkflowRepository()
    job = workflows.create_job("workspace", ["analysis-1"], current_step="chart-request-rendering")
    workflows.transition(job.id, "RUNNING")
    workflows.fail(job.id, "WORKFLOW_TIMEOUT")
    save_job_input(
        storage,
        workspace_id="workspace",
        project_id="project-1",
        job_id=job.id,
        job_type="chart-request",
        payload={"analysis_job_id": "analysis-1", "request_text": "Geliri grafikle göster"},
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


def chart_plan():
    return {
        "state": "READY",
        "chart_type": "BAR",
        "title": "Kırılımlar karşılaştırıldı",
        "description": "Karşılaştırma",
        "reason": "Birden fazla değer var.",
        "data": [{"label": "Ankara", "value": 120.0}],
        "table": {"columns": ["bölge", "gelir"], "rows": [{"bölge": "Ankara", "gelir": 120.0}]},
        "evidence": {"analysis_job_id": "job_1", "tool": "group_mean.v1", "scope_row_count": 15},
    }


def test_chart_request_returns_only_the_existing_verified_chart_plan():
    result = request_chart_view("Bölgelere göre gelirleri grafikle göster", chart_plan())

    assert result["state"] == "READY"
    assert result["chart_plan"] == chart_plan()
    assert "doğrulanmış" in result["message"]


def test_chart_request_asks_for_clarification_when_no_visual_is_requested():
    result = request_chart_view("Gelir neden yükseldi", chart_plan())

    assert result["state"] == "NEEDS_CLARIFICATION"
    assert result["chart_plan"] is None


def test_chart_request_can_use_ai_only_for_safe_view_selection_copy():
    class Provider:
        def complete(self, _request):
            return LLMCompletionResponse(json.dumps({"message": "İstediğiniz görünüm hazır; sayılar yalnız doğrulanmış analizden geliyor."}))

    result = request_chart_view("Bölgelere göre gelirleri karşılaştır", chart_plan(), Provider())

    assert result["state"] == "READY"
    assert result["message"].startswith("İstediğiniz")


def test_chart_request_uses_selected_source_for_an_explicit_time_series_request():
    dataset = parse_csv("sales.csv", b"ay,gelir\n2025-01,100\n2025-02,130\n2025-03,120\n", "ws")

    result = request_chart_view("Aylara gore gelirleri grafikle goster", chart_plan(), dataset=dataset, job_id="job_1")

    assert result["state"] == "READY"
    assert result["chart_plan"]["chart_type"] == "LINE"
    assert result["chart_plan"]["table"]["rows"] == [{"ay": "2025-01", "gelir": 100.0}, {"ay": "2025-02", "gelir": 130.0}, {"ay": "2025-03", "gelir": 120.0}]


def test_chart_request_matches_a_human_metric_name_when_source_has_a_unit_suffix():
    dataset = parse_csv("sales.csv", b"ay,gelir_tl\n2025-01-01,100\n2025-02-01,130\n", "ws")

    result = request_chart_view("Aylara göre gelirleri grafikle göster", chart_plan(), dataset=dataset, job_id="job_1")

    assert result["chart_plan"]["chart_type"] == "LINE"
    assert result["chart_plan"]["table"]["columns"] == ["ay", "gelir_tl"]


def test_chart_request_endpoint_returns_only_the_existing_project_chart_plan(monkeypatch):
    monkeypatch.setattr("app.main.chart_request_service", lambda: None)
    client = TestClient(app)
    workspace_id = str(uuid4())
    company = client.post("/api/workspaces/{0}/companies".format(workspace_id), json={"name": "Görsel İstek Testi"}).json()
    project = client.post("/api/workspaces/{0}/companies/{1}/projects".format(workspace_id, company["id"]), json={"name": "Eylül"}).json()
    dataset = client.post(
        "/api/imports?workspace_id={0}&project_id={1}".format(workspace_id, project["id"]),
        files={"file": ("sales.csv", b"tarih,gelir,bolge\n01.09.2026,100,Ankara\n02.09.2026,140,Ankara\n03.09.2026,180,Izmir\n", "text/csv")},
    ).json()["dataset"]
    analysis = client.post("/api/workspaces/{0}/projects/{1}/datasets/{2}/analysis/agentic".format(workspace_id, project["id"], dataset["id"])).json()

    response = client.post("/api/workspaces/{0}/projects/{1}/analysis/{2}/chart-request".format(workspace_id, project["id"], analysis["job_id"]), json={"request": "Bölgelere göre gelirleri grafikle göster"})

    assert response.status_code == 200
    assert response.json()["state"] == "READY"
    assert response.json()["chart_plan"]["evidence"]["analysis_job_id"] == analysis["job_id"]


def test_chart_request_job_returns_only_the_existing_project_chart_plan(monkeypatch):
    monkeypatch.setattr("app.main.chart_request_service", lambda: None)
    client = TestClient(app)
    workspace_id = str(uuid4())
    company = client.post("/api/workspaces/{0}/companies".format(workspace_id), json={"name": "Görsel İstek Testi"}).json()
    project = client.post("/api/workspaces/{0}/companies/{1}/projects".format(workspace_id, company["id"]), json={"name": "Eylül"}).json()
    dataset = client.post(
        "/api/imports?workspace_id={0}&project_id={1}".format(workspace_id, project["id"]),
        files={"file": ("sales.csv", b"tarih,gelir,bolge\n01.09.2026,100,Ankara\n02.09.2026,140,Ankara\n03.09.2026,180,Izmir\n", "text/csv")},
    ).json()["dataset"]
    analysis = client.post("/api/workspaces/{0}/projects/{1}/datasets/{2}/analysis/agentic".format(workspace_id, project["id"], dataset["id"])).json()

    started = client.post(
        "/api/workspaces/{0}/projects/{1}/analysis/{2}/chart-request/jobs".format(workspace_id, project["id"], analysis["job_id"]),
        json={"request": "Bölgelere göre gelirleri grafikle göster"},
    )
    current = client.get(
        "/api/workspaces/{0}/projects/{1}/analysis/{2}/chart-request/jobs/{3}".format(workspace_id, project["id"], analysis["job_id"], started.json()["id"])
    )

    assert started.status_code == 202
    assert started.json()["current_step"] == "chart-request-planning"
    assert current.status_code == 200
    assert current.json()["current_step"] == "chart-request-complete"
    assert current.json()["result"]["state"] == "READY"
    assert current.json()["result"]["chart_plan"]["evidence"]["analysis_job_id"] == analysis["job_id"]


def test_failed_chart_request_job_retries_from_normalized_persisted_input(monkeypatch):
    if main.PERSISTENT_COMPANY_PROJECTS is not None:
        pytest.skip("In-memory workflow contract test")
    storage = InMemoryObjectStorage()
    monkeypatch.setattr(main, "OBJECT_STORAGE", storage)
    monkeypatch.setattr(main, "chart_request_service", lambda: None)
    original_save = main.save_chart_request_result
    monkeypatch.setattr(main, "save_chart_request_result", lambda *_: (_ for _ in ()).throw(ConnectionError("temporary")))
    client = TestClient(app)
    workspace_id = str(uuid4())
    company = client.post(f"/api/workspaces/{workspace_id}/companies", json={"name": "Grafik tekrar şirketi"}).json()
    project = client.post(f"/api/workspaces/{workspace_id}/companies/{company['id']}/projects", json={"name": "Ekim"}).json()
    dataset = client.post(
        f"/api/imports?workspace_id={workspace_id}&project_id={project['id']}",
        files={"file": ("sales.csv", b"tarih,gelir,bolge\n01.10.2026,100,Ankara\n02.10.2026,140,Izmir\n", "text/csv")},
    ).json()["dataset"]
    analysis = client.post(f"/api/workspaces/{workspace_id}/projects/{project['id']}/datasets/{dataset['id']}/analysis/agentic").json()

    started = client.post(
        f"/api/workspaces/{workspace_id}/projects/{project['id']}/analysis/{analysis['job_id']}/chart-request/jobs",
        json={"request": "  Bölgelere göre gelirleri grafikle göster  "},
    )
    job_id = started.json()["id"]
    envelope = json.loads(storage.get(job_input_ref(workspace_id, job_id)))
    failed = client.get(f"/api/workspaces/{workspace_id}/projects/{project['id']}/analysis/{analysis['job_id']}/chart-request/jobs/{job_id}")
    monkeypatch.setattr(main, "save_chart_request_result", original_save)
    retried = client.post(f"/api/workspaces/{workspace_id}/projects/{project['id']}/jobs/{job_id}/retry")
    completed = client.get(f"/api/workspaces/{workspace_id}/projects/{project['id']}/analysis/{analysis['job_id']}/chart-request/jobs/{job_id}")

    assert started.status_code == 202
    assert envelope["payload"] == {
        "analysis_job_id": analysis["job_id"],
        "request_text": "Bölgelere göre gelirleri grafikle göster",
    }
    assert failed.json()["state"] == "FAILED"
    assert failed.json()["retryable"] is True
    assert retried.status_code == 202
    assert retried.json()["id"] == job_id
    assert retried.json()["retry_count"] == 1
    assert completed.json()["state"] == "COMPLETED"
    assert completed.json()["result"]["state"] == "READY"
    assert completed.json()["retryable"] is False


def test_chart_request_retry_rejects_tampered_request_text(monkeypatch):
    if main.PERSISTENT_COMPANY_PROJECTS is not None:
        pytest.skip("In-memory workflow contract test")
    storage = InMemoryObjectStorage()
    monkeypatch.setattr(main, "OBJECT_STORAGE", storage)
    monkeypatch.setattr(main, "save_chart_request_result", lambda *_: (_ for _ in ()).throw(ConnectionError("temporary")))
    client = TestClient(app)
    workspace_id = str(uuid4())
    company = client.post(f"/api/workspaces/{workspace_id}/companies", json={"name": "Grafik metin şirketi"}).json()
    project = client.post(f"/api/workspaces/{workspace_id}/companies/{company['id']}/projects", json={"name": "Ekim"}).json()
    dataset = client.post(
        f"/api/imports?workspace_id={workspace_id}&project_id={project['id']}",
        files={"file": ("sales.csv", b"tarih,gelir\n01.10.2026,100\n02.10.2026,140\n", "text/csv")},
    ).json()["dataset"]
    analysis = client.post(f"/api/workspaces/{workspace_id}/projects/{project['id']}/datasets/{dataset['id']}/analysis/agentic").json()
    started = client.post(
        f"/api/workspaces/{workspace_id}/projects/{project['id']}/analysis/{analysis['job_id']}/chart-request/jobs",
        json={"request": "Geliri tablo olarak göster"},
    )
    job_id = started.json()["id"]
    ref = job_input_ref(workspace_id, job_id)
    envelope = json.loads(storage.get(ref))
    envelope["payload"]["request_text"] += " "
    storage.put(ref, json.dumps(envelope).encode("utf-8"))

    retried = client.post(f"/api/workspaces/{workspace_id}/projects/{project['id']}/jobs/{job_id}/retry")
    current = client.get(f"/api/workspaces/{workspace_id}/projects/{project['id']}/analysis/{analysis['job_id']}/chart-request/jobs/{job_id}")

    assert retried.status_code == 409
    assert current.status_code == 404


def test_chart_request_retry_rejects_tampered_analysis_scope(monkeypatch):
    if main.PERSISTENT_COMPANY_PROJECTS is not None:
        pytest.skip("In-memory workflow contract test")
    storage = InMemoryObjectStorage()
    monkeypatch.setattr(main, "OBJECT_STORAGE", storage)
    monkeypatch.setattr(main, "save_chart_request_result", lambda *_: (_ for _ in ()).throw(ConnectionError("temporary")))
    client = TestClient(app)
    workspace_id = str(uuid4())
    company = client.post(f"/api/workspaces/{workspace_id}/companies", json={"name": "Grafik kapsam şirketi"}).json()
    project = client.post(f"/api/workspaces/{workspace_id}/companies/{company['id']}/projects", json={"name": "Ekim"}).json()
    dataset = client.post(
        f"/api/imports?workspace_id={workspace_id}&project_id={project['id']}",
        files={"file": ("sales.csv", b"tarih,gelir\n01.10.2026,100\n02.10.2026,140\n", "text/csv")},
    ).json()["dataset"]
    analysis = client.post(f"/api/workspaces/{workspace_id}/projects/{project['id']}/datasets/{dataset['id']}/analysis/agentic").json()
    other_analysis = client.post(f"/api/workspaces/{workspace_id}/projects/{project['id']}/datasets/{dataset['id']}/analysis/agentic").json()
    started = client.post(
        f"/api/workspaces/{workspace_id}/projects/{project['id']}/analysis/{analysis['job_id']}/chart-request/jobs",
        json={"request": "Geliri tablo olarak göster"},
    )
    job_id = started.json()["id"]
    ref = job_input_ref(workspace_id, job_id)
    envelope = json.loads(storage.get(ref))
    envelope["payload"]["analysis_job_id"] = other_analysis["job_id"]
    storage.put(ref, json.dumps(envelope).encode("utf-8"))

    retried = client.post(f"/api/workspaces/{workspace_id}/projects/{project['id']}/jobs/{job_id}/retry")
    original = client.get(f"/api/workspaces/{workspace_id}/projects/{project['id']}/analysis/{analysis['job_id']}/chart-request/jobs/{job_id}")
    other = client.get(f"/api/workspaces/{workspace_id}/projects/{project['id']}/analysis/{other_analysis['job_id']}/chart-request/jobs/{job_id}")

    assert retried.status_code == 409
    assert original.status_code == 404
    assert other.status_code == 404
