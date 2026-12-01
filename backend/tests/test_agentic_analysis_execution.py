import json
from uuid import uuid4

import pytest
from fastapi import BackgroundTasks
from fastapi.testclient import TestClient

from app import main
from app.analysis.agentic_execution import execute_agentic_plan
from app.main import app
from app.services.job_inputs import job_input_ref, save_job_input
from app.services.storage import InMemoryObjectStorage
from app.worker.job_processing import ProjectAgenticAnalysisProcessingHandler, SingleAgenticAnalysisProcessingHandler


def test_single_agentic_analysis_worker_resolves_scoped_request_before_execution():
    calls = []
    request = main.AnalysisRequest(filters={"bolge": "Ankara"})

    class Projects:
        def project_id_for_job(self, job_id):
            assert job_id == "job_analysis"
            return "project-1"

    handler = SingleAgenticAnalysisProcessingHandler(
        Projects(),
        lambda job, project_id: ("dataset-1", request) if job.workspace_id == "workspace" and project_id == "project-1" else None,
        lambda *args: calls.append(args),
    )
    job = type("Job", (), {"id": "job_analysis", "workspace_id": "workspace"})()

    handler(job)

    assert calls == [("workspace", "project-1", "dataset-1", request, job)]


def test_persistent_single_agentic_analysis_dispatches_to_redis_without_api_background_task(monkeypatch):
    queued = []
    monkeypatch.setattr(main, "PERSISTENT_IMPORT_WORKFLOW", object())
    monkeypatch.setattr(main, "RedisJobQueue", lambda _url: type("Queue", (), {"enqueue": lambda self, job_id: queued.append(job_id)})())
    background_tasks = BackgroundTasks()
    workflows = main.WorkflowRepository()
    job = workflows.create_job("workspace", ["dataset-1"], current_step="analysis-planning")

    main.dispatch_project_agentic_analysis_job(
        background_tasks,
        "workspace",
        "project-1",
        object(),
        object(),
        main.AnalysisRequest(),
        workflows,
        object(),
        job,
    )

    assert queued == [job.id]
    assert background_tasks.tasks == []


def test_persistent_single_agentic_analysis_retry_returns_to_redis_queue(monkeypatch):
    storage = InMemoryObjectStorage()
    workflows = main.WorkflowRepository()
    job = workflows.create_job("workspace", ["dataset-1"], current_step="analysis-evidence")
    workflows.transition(job.id, "RUNNING")
    workflows.fail(job.id, "WORKFLOW_TIMEOUT")
    save_job_input(
        storage,
        workspace_id="workspace",
        project_id="project-1",
        job_id=job.id,
        job_type="single-agentic-analysis",
        payload={"dataset_id": "dataset-1", "filters": {}, "filter_plan": [], "connection_id": None},
    )
    queued = []
    dataset = type("Dataset", (), {"id": "dataset-1", "columns": ["gelir"]})()

    class Projects:
        def get_project(self, _workspace_id, _project_id):
            return {"id": "project-1"}

    monkeypatch.setattr(main, "OBJECT_STORAGE", storage)
    monkeypatch.setattr(main, "REVIEW_WORKFLOWS", workflows)
    monkeypatch.setattr(main, "PERSISTENT_IMPORT_WORKFLOW", object())
    monkeypatch.setattr(main, "company_project_repository", lambda: Projects())
    monkeypatch.setattr(main, "project_workflow_jobs", lambda *_: [workflows.get(job.id)])
    monkeypatch.setattr(main, "load_project_dataset", lambda *_: dataset)
    monkeypatch.setattr(main, "RedisJobQueue", lambda _url: type("Queue", (), {"enqueue": lambda self, job_id: queued.append(job_id)})())

    response = TestClient(app).post("/api/workspaces/workspace/projects/project-1/jobs/{0}/retry".format(job.id))

    assert response.status_code == 202
    assert response.json()["state"] == "QUEUED"
    assert response.json()["retry_count"] == 1
    assert queued == [job.id]


def test_project_agentic_analysis_worker_validates_parent_scope_before_execution():
    calls = []

    class Projects:
        def project_id_for_job(self, job_id):
            assert job_id == "job_project_analysis"
            return "project-1"

    handler = ProjectAgenticAnalysisProcessingHandler(
        Projects(),
        lambda job, project_id: job.workspace_id == "workspace" and project_id == "project-1",
        lambda *args: calls.append(args),
    )
    job = type("Job", (), {"id": "job_project_analysis", "workspace_id": "workspace"})()

    handler(job)

    assert calls == [("workspace", "project-1", job)]


def test_persistent_project_agentic_analysis_dispatches_to_redis_without_api_background_task(monkeypatch):
    queued = []
    monkeypatch.setattr(main, "PERSISTENT_IMPORT_WORKFLOW", object())
    monkeypatch.setattr(main, "RedisJobQueue", lambda _url: type("Queue", (), {"enqueue": lambda self, job_id: queued.append(job_id)})())
    background_tasks = BackgroundTasks()
    workflows = main.WorkflowRepository()
    job = workflows.create_job("workspace", ["dataset-1"], current_step="project-analysis-planning")

    main.dispatch_all_project_agentic_analysis_job(
        background_tasks, "workspace", "project-1", object(), workflows, job
    )

    assert queued == [job.id]
    assert background_tasks.tasks == []


def test_persistent_project_agentic_analysis_retry_returns_to_redis_queue(monkeypatch):
    storage = InMemoryObjectStorage()
    workflows = main.WorkflowRepository()
    job = workflows.create_job("workspace", ["dataset-1"], current_step="project-analysis-evidence")
    workflows.transition(job.id, "RUNNING")
    workflows.fail(job.id, "WORKFLOW_TIMEOUT")
    save_job_input(
        storage,
        workspace_id="workspace",
        project_id="project-1",
        job_id=job.id,
        job_type="project-agentic-analysis",
        payload={},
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


def plan():
    return {"quality": {"issue_count": 2, "by_type": {"missing": 2}}, "intents": [
        {"intent": "quality", "fields": [], "reason": "Kaliteyi kontrol edin.", "priority": 1},
        {"intent": "trend", "fields": ["tarih", "gelir"], "reason": "Degisimi inceleyin.", "priority": 2},
        {"intent": "comparison", "fields": ["bolge", "gelir"], "reason": "Bolgeyi karsilastirin.", "priority": 3},
        {"intent": "qualitative", "fields": ["not"], "reason": "Metni inceleyin.", "priority": 4},
    ]}


def test_agentic_executor_runs_only_registered_tools_and_reviews_text_with_pii_masking():
    runs, skipped = execute_agentic_plan(
        plan(),
        {"tarih": [1, 2, 3], "gelir": [100.0, 140.0, 180.0], "bolge": ["A", "A", "B"], "not": ["Teslimat gecikti", "Teslimat iyiydi", "Destek iyiydi"]},
        3, {"tarih", "gelir", "bolge", "not"},
    )

    assert [item["tool"] for item in runs] == ["quality.review.v1", "trend.v1", "group_mean.v1", "qualitative.review.v1"]
    assert all(item["verifier"]["state"] == "VERIFIED" for item in runs)
    assert all(item["verifier"]["causality"] == "NOT_INFERRED" for item in runs)
    assert skipped == []
    qualitative = next(item for item in runs if item["tool"] == "qualitative.review.v1")
    assert qualitative["result"]["usable_text_count"] == 3


def test_agentic_executor_fails_closed_when_plan_references_a_disallowed_field():
    unsafe = plan()
    unsafe["intents"][1]["fields"] = ["tarih", "email"]
    try:
        execute_agentic_plan(unsafe, {"tarih": [1, 2], "email": ["a", "b"]}, 2, {"tarih"})
    except Exception as exc:
        assert "proje alan sınırını" in str(exc)
    else:
        raise AssertionError("Unsafe field must be rejected")


def test_agentic_analysis_endpoint_persists_verified_project_scoped_evidence():
    client = TestClient(app)
    workspace_id = str(uuid4())
    company = client.post("/api/workspaces/{0}/companies".format(workspace_id), json={"name": "Ajan Testi"}).json()
    project = client.post("/api/workspaces/{0}/companies/{1}/projects".format(workspace_id, company["id"]), json={"name": "Eylul", "objective": "Gelir degisimini anlamak"}).json()
    dataset = client.post(
        "/api/imports?workspace_id={0}&project_id={1}".format(workspace_id, project["id"]),
        files={"file": ("sales.csv", b"tarih,gelir,bolge\n01.09.2026,100,Ankara\n02.09.2026,140,Ankara\n03.09.2026,180,Izmir\n", "text/csv")},
    ).json()["dataset"]
    secondary = client.post(
        "/api/imports?workspace_id={0}&project_id={1}".format(workspace_id, project["id"]),
        files={"file": ("yorumlar.csv", b"bolge,yorum\nAnkara,Teslimat gecikti\nIzmir,Destek iyiydi\n", "text/csv")},
    ).json()["dataset"]

    response = client.post("/api/workspaces/{0}/projects/{1}/datasets/{2}/analysis/agentic".format(workspace_id, project["id"], dataset["id"]))
    details = client.get("/api/workspaces/{0}/projects/{1}/analysis/{2}".format(workspace_id, project["id"], response.json()["job_id"]))

    assert response.status_code == 201
    assert response.json()["tool_runs"]
    assert all(item["arguments"]["verifier"]["pii_checked"] is True for item in response.json()["tool_runs"])
    assert details.status_code == 200
    assert all(item["arguments"]["verifier"]["scope_row_count"] == 3 for item in details.json()["items"])
    scope = details.json()["items"][0]["arguments"]["source_scope"]
    assert scope["included"] == [{"dataset_id": dataset["id"], "name": "sales"}]
    assert scope["excluded"] == [{"dataset_id": secondary["id"], "name": "yorumlar", "reason": "Bu kaynak doğrudan bu hesapta kullanılmadı; ancak ortak zaman veya kategori bağlamı doğrulandı."}]
    assert scope["related_sources"] == [{"dataset_id": secondary["id"], "name": "yorumlar", "context": [{"left_field": "bolge", "right_field": "bolge", "coverage": 100.0}]}]


def test_failed_agentic_analysis_retries_with_scoped_join_without_duplicate_tool_runs(monkeypatch):
    if main.PERSISTENT_COMPANY_PROJECTS is not None:
        pytest.skip("In-memory workflow contract test")
    storage = InMemoryObjectStorage()
    monkeypatch.setattr(main, "OBJECT_STORAGE", storage)
    original_save = main.save_agentic_skipped_intents
    monkeypatch.setattr(main, "save_agentic_skipped_intents", lambda *_: (_ for _ in ()).throw(ConnectionError("temporary")))
    client = TestClient(app, raise_server_exceptions=False)
    workspace_id = str(uuid4())
    company = client.post(f"/api/workspaces/{workspace_id}/companies", json={"name": "Ajan tekrar şirketi"}).json()
    project = client.post(
        f"/api/workspaces/{workspace_id}/companies/{company['id']}/projects",
        json={"name": "Ekim", "objective": "Gelir değişimini anlamak"},
    ).json()
    sales = client.post(
        f"/api/imports?workspace_id={workspace_id}&project_id={project['id']}",
        files={"file": ("sales.csv", b"customer_id,tarih,gelir,bolge\nc1,01.10.2026,100,Ankara\nc2,02.10.2026,140,Ankara\nc3,03.10.2026,180,Izmir\n", "text/csv")},
    ).json()["dataset"]
    customers = client.post(
        f"/api/imports?workspace_id={workspace_id}&project_id={project['id']}",
        files={"file": ("customers.csv", b"customer_id,segment\nc1,Yeni\nc2,Sadik\nc3,Yeni\n", "text/csv")},
    ).json()["dataset"]
    connection = client.post(
        f"/api/workspaces/{workspace_id}/projects/{project['id']}/connections",
        json={"left_dataset_id": sales["id"], "right_dataset_id": customers["id"]},
    ).json()

    started = client.post(
        f"/api/workspaces/{workspace_id}/projects/{project['id']}/datasets/{sales['id']}/analysis/agentic/jobs",
        json={"filters": {"bolge": "Ankara"}, "connection_id": connection["id"]},
    )
    job_id = started.json()["id"]
    envelope = json.loads(storage.get(job_input_ref(workspace_id, job_id)))
    failed = client.get(f"/api/workspaces/{workspace_id}/projects/{project['id']}/analysis/{job_id}")
    first_run_count = len(failed.json()["items"])
    monkeypatch.setattr(main, "save_agentic_skipped_intents", original_save)
    retried = client.post(f"/api/workspaces/{workspace_id}/projects/{project['id']}/jobs/{job_id}/retry")
    completed = client.get(f"/api/workspaces/{workspace_id}/projects/{project['id']}/analysis/{job_id}")

    assert started.status_code == 202
    assert envelope["payload"] == {
        "dataset_id": sales["id"],
        "filters": {"bolge": "Ankara"},
        "filter_plan": [],
        "connection_id": connection["id"],
    }
    assert failed.json()["state"] == "FAILED"
    assert failed.json()["retryable"] is True
    assert first_run_count > 0
    assert retried.status_code == 202
    assert retried.json()["id"] == job_id
    assert retried.json()["retry_count"] == 1
    assert completed.json()["state"] == "COMPLETED"
    assert len(completed.json()["items"]) == first_run_count
    assert all(item["arguments"]["query"]["join"]["connection_id"] == connection["id"] for item in completed.json()["items"])
    assert completed.json()["retryable"] is False


def test_agentic_analysis_retry_rejects_tampered_connection_scope(monkeypatch):
    if main.PERSISTENT_COMPANY_PROJECTS is not None:
        pytest.skip("In-memory workflow contract test")
    storage = InMemoryObjectStorage()
    monkeypatch.setattr(main, "OBJECT_STORAGE", storage)
    monkeypatch.setattr(main, "execute_agentic_and_record", lambda *_args, **_kwargs: (_ for _ in ()).throw(ConnectionError("temporary")))
    client = TestClient(app, raise_server_exceptions=False)
    workspace_id = str(uuid4())
    company = client.post(f"/api/workspaces/{workspace_id}/companies", json={"name": "Ajan kapsam şirketi"}).json()
    project = client.post(f"/api/workspaces/{workspace_id}/companies/{company['id']}/projects", json={"name": "Ekim"}).json()
    dataset = client.post(
        f"/api/imports?workspace_id={workspace_id}&project_id={project['id']}",
        files={"file": ("sales.csv", b"tarih,gelir\n01.10.2026,100\n02.10.2026,140\n", "text/csv")},
    ).json()["dataset"]

    started = client.post(f"/api/workspaces/{workspace_id}/projects/{project['id']}/datasets/{dataset['id']}/analysis/agentic/jobs")
    job_id = started.json()["id"]
    ref = job_input_ref(workspace_id, job_id)
    envelope = json.loads(storage.get(ref))
    envelope["payload"]["connection_id"] = "connection-from-another-scope"
    storage.put(ref, json.dumps(envelope).encode("utf-8"))

    retried = client.post(f"/api/workspaces/{workspace_id}/projects/{project['id']}/jobs/{job_id}/retry")
    details = client.get(f"/api/workspaces/{workspace_id}/projects/{project['id']}/analysis/{job_id}")

    assert retried.status_code == 409
    assert details.status_code == 404


def test_all_source_agentic_analysis_runs_eligible_sources_separately_and_reports_waiting_sources():
    client = TestClient(app)
    workspace_id = str(uuid4())
    company = client.post(f"/api/workspaces/{workspace_id}/companies", json={"name": "Toplu Analiz"}).json()
    project = client.post(f"/api/workspaces/{workspace_id}/companies/{company['id']}/projects", json={"name": "Ekim"}).json()
    sales = client.post(f"/api/imports?workspace_id={workspace_id}&project_id={project['id']}", files={"file": ("satis.csv", b"tarih,gelir\n01.10.2026,100\n02.10.2026,140\n", "text/csv")}).json()["dataset"]
    comments = client.post(f"/api/imports?workspace_id={workspace_id}&project_id={project['id']}", files={"file": ("yorum.csv", b"yorum\nTeslimat gecikti\nDestek iyiydi\n", "text/csv")}).json()["dataset"]
    empty = client.post(f"/api/imports?workspace_id={workspace_id}&project_id={project['id']}", files={"file": ("bos.csv", b"yorum\n", "text/csv")}).json()["dataset"]

    response = client.post(f"/api/workspaces/{workspace_id}/projects/{project['id']}/analysis/agentic")

    assert response.status_code == 201
    payload = response.json()
    assert payload["state"] == "COMPLETED"
    assert {item["name"] for item in payload["items"]} == {"satis", "yorum"}
    by_name = {item["name"]: item for item in payload["items"]}
    assert all(item["state"] == "COMPLETED" and item["job_id"] for item in payload["items"])
    assert by_name["satis"]["insight_id"]
    assert by_name["yorum"]["insight_id"] is None
    assert payload["excluded"] == [{"dataset_id": empty["id"], "name": "bos", "reason": "Kaynakta analiz edilecek kayıt bulunamadı."}]

    insights = client.get(f"/api/workspaces/{workspace_id}/projects/{project['id']}/insights").json()["items"]
    assert {item["dataset_id"] for item in insights} == {sales["id"]}
    assert all(item["result"]["evidence"]["trace"]["auto_generated_by"] == "all-source-analysis.v1" for item in insights)

    repeat = client.post(f"/api/workspaces/{workspace_id}/projects/{project['id']}/analysis/agentic")
    assert repeat.status_code == 201
    assert {item["insight_id"] for item in repeat.json()["items"] if item["insight_id"]} == {item["id"] for item in insights}
    assert len(client.get(f"/api/workspaces/{workspace_id}/projects/{project['id']}/insights").json()["items"]) == 1


def test_selected_project_sources_define_the_durable_analysis_scope(monkeypatch):
    storage = main.OBJECT_STORAGE if main.PERSISTENT_COMPANY_PROJECTS is not None else InMemoryObjectStorage()
    if main.PERSISTENT_COMPANY_PROJECTS is None:
        monkeypatch.setattr(main, "OBJECT_STORAGE", storage)
    client = TestClient(app)
    workspace_id = str(uuid4())
    company = client.post(f"/api/workspaces/{workspace_id}/companies", json={"name": "Seçili Kaynaklar"}).json()
    project = client.post(f"/api/workspaces/{workspace_id}/companies/{company['id']}/projects", json={"name": "Kasım"}).json()
    sales_import = client.post(
        f"/api/imports?workspace_id={workspace_id}&project_id={project['id']}",
        files={"file": ("satis.csv", b"tarih,gelir\n01.11.2026,100\n02.11.2026,140\n", "text/csv")},
    ).json()
    comments_import = client.post(
        f"/api/imports?workspace_id={workspace_id}&project_id={project['id']}",
        files={"file": ("yorum.csv", b"yorum\nTeslimat gecikti\nDestek iyiydi\n", "text/csv")},
    ).json()
    sales = sales_import["dataset"]
    comments = comments_import["dataset"]
    queued_job_ids = [sales_import["job"]["job_id"], comments_import["job"]["job_id"]]

    try:
        started = client.post(
            f"/api/workspaces/{workspace_id}/projects/{project['id']}/analysis/agentic/jobs",
            json={"dataset_ids": [sales["id"]]},
        )
        job_id = started.json()["id"]
        queued_job_ids.append(job_id)
        envelope = json.loads(storage.get(job_input_ref(workspace_id, job_id)))
        current = client.get(f"/api/workspaces/{workspace_id}/projects/{project['id']}/analysis/agentic/jobs/{job_id}")

        assert started.status_code == 202
        assert started.json()["dataset_version_ids"] == [sales["id"]]
        assert envelope["payload"] == {"dataset_ids": [sales["id"]]}
        assert current.status_code == 200
        if main.PERSISTENT_COMPANY_PROJECTS is None:
            assert current.json()["state"] == "COMPLETED"
            assert [item["dataset_id"] for item in current.json()["result"]["items"]] == [sales["id"]]
            assert current.json()["result"]["excluded"] == []
            assert comments["id"] not in {item["dataset_id"] for item in current.json()["result"]["items"]}
            latest = client.get(
                f"/api/workspaces/{workspace_id}/projects/{project['id']}/analysis/agentic/jobs/latest"
            )
            assert latest.status_code == 200
            assert latest.json()["item"]["id"] == job_id
            assert latest.json()["item"]["dataset_version_ids"] == [sales["id"]]
            assert [item["dataset_id"] for item in latest.json()["item"]["result"]["items"]] == [sales["id"]]
            history = client.get(
                f"/api/workspaces/{workspace_id}/projects/{project['id']}/analysis/agentic/jobs/history"
            )
            assert history.status_code == 200
            assert [item["id"] for item in history.json()["items"]] == [job_id]
            assert history.json()["items"][0]["dataset_version_ids"] == [sales["id"]]
            assert [item["dataset_id"] for item in history.json()["items"][0]["result"]["items"]] == [sales["id"]]
            empty_project = client.post(
                f"/api/workspaces/{workspace_id}/companies/{company['id']}/projects",
                json={"name": "Analizsiz proje"},
            ).json()
            empty_latest = client.get(
                f"/api/workspaces/{workspace_id}/projects/{empty_project['id']}/analysis/agentic/jobs/latest"
            )
            assert empty_latest.status_code == 200
            assert empty_latest.json() == {"item": None}
            empty_history = client.get(
                f"/api/workspaces/{workspace_id}/projects/{empty_project['id']}/analysis/agentic/jobs/history"
            )
            assert empty_history.status_code == 200
            assert empty_history.json() == {"items": []}
        else:
            assert current.json()["state"] == "QUEUED"
    finally:
        if main.PERSISTENT_JOB_QUEUE is not None:
            for queued_job_id in queued_job_ids:
                main.PERSISTENT_JOB_QUEUE.discard(queued_job_id)


def test_project_analysis_selection_rejects_empty_duplicate_and_project_external_sources():
    client = TestClient(app)
    workspace_id = str(uuid4())
    company = client.post(f"/api/workspaces/{workspace_id}/companies", json={"name": "Kapsam Kontrolü"}).json()
    project = client.post(f"/api/workspaces/{workspace_id}/companies/{company['id']}/projects", json={"name": "Kasım"}).json()
    other_project = client.post(f"/api/workspaces/{workspace_id}/companies/{company['id']}/projects", json={"name": "Aralık"}).json()
    selected = client.post(
        f"/api/imports?workspace_id={workspace_id}&project_id={project['id']}",
        files={"file": ("satis.csv", b"gelir\n100\n140\n", "text/csv")},
    ).json()["dataset"]
    external = client.post(
        f"/api/imports?workspace_id={workspace_id}&project_id={other_project['id']}",
        files={"file": ("diger.csv", b"gelir\n80\n90\n", "text/csv")},
    ).json()["dataset"]
    endpoint = f"/api/workspaces/{workspace_id}/projects/{project['id']}/analysis/agentic/jobs"

    empty = client.post(endpoint, json={"dataset_ids": []})
    duplicate = client.post(endpoint, json={"dataset_ids": [selected["id"], selected["id"]]})
    external_scope = client.post(endpoint, json={"dataset_ids": [external["id"]]})

    assert empty.status_code == 422
    assert duplicate.status_code == 422
    assert duplicate.json()["detail"] == "Aynı kaynak birden fazla seçilemez."
    assert external_scope.status_code == 422
    assert external_scope.json()["detail"] == "Seçilen kaynaklardan biri bu projede bulunamadı."


def test_failed_project_agentic_analysis_reuses_child_checkpoint_on_retry(monkeypatch):
    if main.PERSISTENT_COMPANY_PROJECTS is not None:
        pytest.skip("In-memory workflow contract test")
    storage = InMemoryObjectStorage()
    monkeypatch.setattr(main, "OBJECT_STORAGE", storage)
    original_save = main.save_project_agentic_result
    monkeypatch.setattr(main, "save_project_agentic_result", lambda *_: (_ for _ in ()).throw(ConnectionError("temporary")))
    client = TestClient(app)
    workspace_id = str(uuid4())
    company = client.post(f"/api/workspaces/{workspace_id}/companies", json={"name": "Toplu analiz tekrar şirketi"}).json()
    project = client.post(
        f"/api/workspaces/{workspace_id}/companies/{company['id']}/projects",
        json={"name": "Ekim", "objective": "Gelir değişimini anlamak"},
    ).json()
    dataset = client.post(
        f"/api/imports?workspace_id={workspace_id}&project_id={project['id']}",
        files={"file": ("sales.csv", b"tarih,gelir\n01.10.2026,100\n02.10.2026,140\n03.10.2026,180\n", "text/csv")},
    ).json()["dataset"]

    started = client.post(f"/api/workspaces/{workspace_id}/projects/{project['id']}/analysis/agentic/jobs")
    job_id = started.json()["id"]
    envelope = json.loads(storage.get(job_input_ref(workspace_id, job_id)))
    failed = client.get(f"/api/workspaces/{workspace_id}/projects/{project['id']}/analysis/agentic/jobs/{job_id}")
    first_child_ids = {
        job.id for job in main.REVIEW_WORKFLOWS.list_all() if job.parent_job_id == job_id
    }
    first_insights = client.get(f"/api/workspaces/{workspace_id}/projects/{project['id']}/insights").json()["items"]
    monkeypatch.setattr(main, "save_project_agentic_result", original_save)
    retried = client.post(f"/api/workspaces/{workspace_id}/projects/{project['id']}/jobs/{job_id}/retry")
    completed = client.get(f"/api/workspaces/{workspace_id}/projects/{project['id']}/analysis/agentic/jobs/{job_id}")
    final_child_ids = {
        job.id for job in main.REVIEW_WORKFLOWS.list_all() if job.parent_job_id == job_id
    }
    final_insights = client.get(f"/api/workspaces/{workspace_id}/projects/{project['id']}/insights").json()["items"]

    assert started.status_code == 202
    assert envelope["payload"] == {"dataset_ids": [dataset["id"]]}
    assert failed.json()["state"] == "FAILED"
    assert failed.json()["retryable"] is True
    assert len(first_child_ids) == 1
    assert first_insights
    assert retried.status_code == 202
    assert retried.json()["id"] == job_id
    assert retried.json()["retry_count"] == 1
    assert completed.json()["state"] == "COMPLETED"
    assert {item["job_id"] for item in completed.json()["result"]["items"]} == first_child_ids
    assert final_child_ids == first_child_ids
    assert {item["id"] for item in final_insights} == {item["id"] for item in first_insights}
    assert completed.json()["retryable"] is False


def test_project_agentic_analysis_retry_rejects_tampered_empty_payload(monkeypatch):
    if main.PERSISTENT_COMPANY_PROJECTS is not None:
        pytest.skip("In-memory workflow contract test")
    storage = InMemoryObjectStorage()
    monkeypatch.setattr(main, "OBJECT_STORAGE", storage)
    monkeypatch.setattr(main, "save_project_agentic_result", lambda *_: (_ for _ in ()).throw(ConnectionError("temporary")))
    client = TestClient(app)
    workspace_id = str(uuid4())
    company = client.post(f"/api/workspaces/{workspace_id}/companies", json={"name": "Toplu analiz kapsam şirketi"}).json()
    project = client.post(f"/api/workspaces/{workspace_id}/companies/{company['id']}/projects", json={"name": "Ekim"}).json()
    client.post(
        f"/api/imports?workspace_id={workspace_id}&project_id={project['id']}",
        files={"file": ("sales.csv", b"tarih,gelir\n01.10.2026,100\n02.10.2026,140\n", "text/csv")},
    )

    started = client.post(f"/api/workspaces/{workspace_id}/projects/{project['id']}/analysis/agentic/jobs")
    job_id = started.json()["id"]
    ref = job_input_ref(workspace_id, job_id)
    envelope = json.loads(storage.get(ref))
    envelope["payload"] = {"unexpected": "field"}
    storage.put(ref, json.dumps(envelope).encode("utf-8"))

    retried = client.post(f"/api/workspaces/{workspace_id}/projects/{project['id']}/jobs/{job_id}/retry")
    current = client.get(f"/api/workspaces/{workspace_id}/projects/{project['id']}/analysis/agentic/jobs/{job_id}")

    assert retried.status_code == 409
    assert current.status_code == 404


def test_adding_a_source_keeps_prior_project_sources_in_the_analysis_scope():
    client = TestClient(app)
    workspace_id = str(uuid4())
    company = client.post("/api/workspaces/{0}/companies".format(workspace_id), json={"name": "Kaynak Biriktirme"}).json()
    project = client.post(
        "/api/workspaces/{0}/companies/{1}/projects".format(workspace_id, company["id"]),
        json={"name": "Eylül verileri"},
    ).json()

    first = client.post(
        "/api/imports?workspace_id={0}&project_id={1}".format(workspace_id, project["id"]),
        files={"file": ("ilk-satis.csv", b"tarih,gelir\n01.09.2026,100\n02.09.2026,120\n", "text/csv")},
    ).json()["dataset"]
    second = client.post(
        "/api/imports?workspace_id={0}&project_id={1}".format(workspace_id, project["id"]),
        files={"file": ("ek-satis.csv", b"tarih,gelir\n03.09.2026,140\n04.09.2026,160\n", "text/csv")},
    ).json()["dataset"]

    sources = client.get("/api/workspaces/{0}/projects/{1}/datasets".format(workspace_id, project["id"]))
    analysis = client.post("/api/workspaces/{0}/projects/{1}/analysis/agentic".format(workspace_id, project["id"]))

    assert sources.status_code == 200
    assert {item["id"] for item in sources.json()["items"]} == {first["id"], second["id"]}
    assert analysis.status_code == 201
    assert {item["dataset_id"] for item in analysis.json()["items"]} == {first["id"], second["id"]}


def test_forecast_endpoint_refuses_short_history_in_plain_language():
    client = TestClient(app)
    workspace_id = str(uuid4())
    company = client.post("/api/workspaces/{0}/companies".format(workspace_id), json={"name": "Tahmin Testi"}).json()
    project = client.post("/api/workspaces/{0}/companies/{1}/projects".format(workspace_id, company["id"]), json={"name": "Eylul"}).json()
    dataset = client.post(
        "/api/imports?workspace_id={0}&project_id={1}".format(workspace_id, project["id"]),
        files={"file": ("sales.csv", b"tarih,gelir\n01.09.2026,100\n02.09.2026,140\n03.09.2026,180\n", "text/csv")},
    ).json()["dataset"]
    analysis = client.post("/api/workspaces/{0}/projects/{1}/datasets/{2}/analysis/agentic".format(workspace_id, project["id"], dataset["id"])).json()

    response = client.get("/api/workspaces/{0}/projects/{1}/analysis/{2}/forecast".format(workspace_id, project["id"], analysis["job_id"]))

    assert response.status_code == 200
    assert response.json()["state"] == "NOT_READY"
    assert "12" in response.json()["message"]
