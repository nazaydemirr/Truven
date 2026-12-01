import json
from uuid import uuid4

import pytest
from fastapi import BackgroundTasks
from fastapi.testclient import TestClient

from app import main
from app.main import app
from app.services.data_engine import parse_csv
from app.services.filter_planning import apply_filter_plan, build_filter_preview
from app.services.job_inputs import job_input_ref, save_job_input
from app.services.storage import InMemoryObjectStorage
from app.worker.job_processing import FilterPreviewProcessingHandler


def test_filter_preview_worker_resolves_scoped_input_before_execution():
    calls = []

    class Projects:
        def project_id_for_job(self, job_id):
            assert job_id == "job_filter"
            return "project-1"

    handler = FilterPreviewProcessingHandler(
        Projects(),
        lambda job, project_id: ("dataset-1", "gelir 150 üzeri") if job.workspace_id == "workspace" and project_id == "project-1" else None,
        lambda *args: calls.append(args),
    )
    job = type("Job", (), {"id": "job_filter", "workspace_id": "workspace"})()

    handler(job)

    assert calls == [("workspace", "project-1", "dataset-1", "gelir 150 üzeri", job)]


def test_persistent_filter_preview_dispatches_to_redis_without_api_background_task(monkeypatch):
    queued = []
    monkeypatch.setattr(main, "PERSISTENT_IMPORT_WORKFLOW", object())
    monkeypatch.setattr(main, "RedisJobQueue", lambda _url: type("Queue", (), {"enqueue": lambda self, job_id: queued.append(job_id)})())
    background_tasks = BackgroundTasks()
    workflows = main.WorkflowRepository()
    job = workflows.create_job("workspace", ["dataset-1"], current_step="filter-preview-planning")

    main.dispatch_project_filter_preview_job(
        background_tasks, "workspace", "project-1", "dataset-1", "gelir 150 üzeri", workflows, job
    )

    assert queued == [job.id]
    assert background_tasks.tasks == []


def test_persistent_filter_preview_retry_returns_to_redis_queue(monkeypatch):
    storage = InMemoryObjectStorage()
    workflows = main.WorkflowRepository()
    job = workflows.create_job("workspace", ["dataset-1"], current_step="filter-preview-matching")
    workflows.transition(job.id, "RUNNING")
    workflows.fail(job.id, "WORKFLOW_TIMEOUT")
    save_job_input(
        storage,
        workspace_id="workspace",
        project_id="project-1",
        job_id=job.id,
        job_type="filter-preview",
        payload={"dataset_id": "dataset-1", "request_text": "gelir 150 üzeri"},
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


def dataset():
    return parse_csv("sales.csv", b"bolge,gelir,email\nAnkara,120,a@example.com\nIzmir,240,b@example.com\n", "ws")


def test_filter_preview_creates_a_safe_non_mutating_numeric_plan():
    result = build_filter_preview(dataset(), "gelir 150 üzeri")
    assert result["state"] == "READY"
    assert result["filters"] == [{"field": "gelir", "operator": "GT", "value": "150", "label": "gelir üzerinde 150"}]
    assert result["matching_row_count"] == 1


def test_filter_preview_rejects_pii_field_and_does_not_change_rows():
    source = dataset(); result = build_filter_preview(source, "email a@example.com")
    assert result["state"] == "NEEDS_CLARIFICATION"
    assert len(source.rows) == 2


def test_filter_plan_applies_only_to_an_analysis_copy():
    source = dataset()
    rows = apply_filter_plan(source, [{"field": "gelir", "operator": "GT", "value": "150"}])
    assert rows == [{"bolge": "Izmir", "gelir": "240", "email": "b@example.com"}]
    assert len(source.rows) == 2


def test_filter_preview_understands_a_year_and_visible_category_without_field_names():
    source = parse_csv(
        "sales.csv",
        b"ay,bolge,gelir\n2025-01,Marmara,120\n2025-02,Ege,240\n2024-01,Marmara,90\n",
        "ws",
    )

    result = build_filter_preview(source, "2025 yilinda Marmara bolgesindeki satislari getir")

    assert result["state"] == "READY"
    assert result["matching_row_count"] == 1
    assert [(item["field"], item["operator"], item["value"]) for item in result["filters"]] == [
        ("ay", "CONTAINS", "2025"),
        ("bolge", "EQ", "Marmara"),
    ]


def test_filter_preview_job_returns_result_for_selected_dataset():
    client = TestClient(app)
    workspace_id = str(uuid4())
    company = client.post("/api/workspaces/{0}/companies".format(workspace_id), json={"name": "Filtre Testi"}).json()
    project = client.post("/api/workspaces/{0}/companies/{1}/projects".format(workspace_id, company["id"]), json={"name": "Eylul"}).json()
    imported = client.post(
        "/api/imports?workspace_id={0}&project_id={1}".format(workspace_id, project["id"]),
        files={"file": ("sales.csv", b"bolge,gelir\nAnkara,120\nIzmir,240\n", "text/csv")},
    ).json()["dataset"]

    started = client.post(
        "/api/workspaces/{0}/projects/{1}/datasets/{2}/filter-preview/jobs".format(workspace_id, project["id"], imported["id"]),
        json={"request": "gelir 150 üzeri"},
    )
    current = client.get(
        "/api/workspaces/{0}/projects/{1}/datasets/{2}/filter-preview/jobs/{3}".format(workspace_id, project["id"], imported["id"], started.json()["id"])
    )

    assert started.status_code == 202
    assert started.json()["current_step"] == "filter-preview-planning"
    assert current.status_code == 200
    assert current.json()["current_step"] == "filter-preview-complete"
    assert current.json()["result"]["matching_row_count"] == 1


def test_failed_filter_preview_can_retry_from_scoped_input(monkeypatch):
    if main.PERSISTENT_COMPANY_PROJECTS is not None:
        pytest.skip("In-memory workflow contract test")
    storage = InMemoryObjectStorage()
    monkeypatch.setattr(main, "OBJECT_STORAGE", storage)
    client = TestClient(app)
    workspace_id = str(uuid4())
    company = client.post(f"/api/workspaces/{workspace_id}/companies", json={"name": "Filtre tekrar şirketi"}).json()
    project = client.post(f"/api/workspaces/{workspace_id}/companies/{company['id']}/projects", json={"name": "Ekim"}).json()
    dataset_record = client.post(
        f"/api/imports?workspace_id={workspace_id}&project_id={project['id']}",
        files={"file": ("sales.csv", b"bolge,gelir\nAnkara,120\nIzmir,240\n", "text/csv")},
    ).json()["dataset"]
    original_save = main.save_filter_preview_result
    monkeypatch.setattr(main, "save_filter_preview_result", lambda *_: (_ for _ in ()).throw(ConnectionError("temporary")))

    started = client.post(
        f"/api/workspaces/{workspace_id}/projects/{project['id']}/datasets/{dataset_record['id']}/filter-preview/jobs",
        json={"request": "  gelir 150 üzeri  "},
    )
    job_id = started.json()["id"]
    envelope = json.loads(storage.get(job_input_ref(workspace_id, job_id)))
    failed = client.get(f"/api/workspaces/{workspace_id}/projects/{project['id']}/datasets/{dataset_record['id']}/filter-preview/jobs/{job_id}")
    monkeypatch.setattr(main, "save_filter_preview_result", original_save)
    retried = client.post(f"/api/workspaces/{workspace_id}/projects/{project['id']}/jobs/{job_id}/retry")
    completed = client.get(f"/api/workspaces/{workspace_id}/projects/{project['id']}/datasets/{dataset_record['id']}/filter-preview/jobs/{job_id}")

    assert started.status_code == 202
    assert envelope["payload"] == {"dataset_id": dataset_record["id"], "request_text": "gelir 150 üzeri"}
    assert failed.json()["state"] == "FAILED"
    assert failed.json()["retryable"] is True
    assert retried.status_code == 202
    assert retried.json()["id"] == job_id
    assert retried.json()["retry_count"] == 1
    assert completed.json()["state"] == "COMPLETED"
    assert completed.json()["result"]["matching_row_count"] == 1
    assert completed.json()["retryable"] is False


def test_filter_preview_retry_rejects_tampered_text_and_dataset_scope(monkeypatch):
    if main.PERSISTENT_COMPANY_PROJECTS is not None:
        pytest.skip("In-memory workflow contract test")
    storage = InMemoryObjectStorage()
    monkeypatch.setattr(main, "OBJECT_STORAGE", storage)
    client = TestClient(app)
    workspace_id = str(uuid4())
    company = client.post(f"/api/workspaces/{workspace_id}/companies", json={"name": "Filtre kapsam şirketi"}).json()
    project = client.post(f"/api/workspaces/{workspace_id}/companies/{company['id']}/projects", json={"name": "Ekim"}).json()
    dataset_record = client.post(
        f"/api/imports?workspace_id={workspace_id}&project_id={project['id']}",
        files={"file": ("sales.csv", b"bolge,gelir\nAnkara,120\n", "text/csv")},
    ).json()["dataset"]
    other_dataset = client.post(
        f"/api/imports?workspace_id={workspace_id}&project_id={project['id']}",
        files={"file": ("costs.csv", b"bolge,maliyet\nAnkara,80\n", "text/csv")},
    ).json()["dataset"]
    monkeypatch.setattr(main, "save_filter_preview_result", lambda *_: (_ for _ in ()).throw(ConnectionError("temporary")))

    started = client.post(
        f"/api/workspaces/{workspace_id}/projects/{project['id']}/datasets/{dataset_record['id']}/filter-preview/jobs",
        json={"request": "gelir 100 üzeri"},
    )
    job_id = started.json()["id"]
    ref = job_input_ref(workspace_id, job_id)
    envelope = json.loads(storage.get(ref))
    envelope["payload"]["request_text"] = "  gelir 100 üzeri  "
    storage.put(ref, json.dumps(envelope).encode("utf-8"))
    unnormalized_retry = client.post(f"/api/workspaces/{workspace_id}/projects/{project['id']}/jobs/{job_id}/retry")
    envelope["payload"] = {"dataset_id": other_dataset["id"], "request_text": "maliyet 50 üzeri"}
    storage.put(ref, json.dumps(envelope).encode("utf-8"))

    wrong_scope_retry = client.post(f"/api/workspaces/{workspace_id}/projects/{project['id']}/jobs/{job_id}/retry")
    wrong_dataset = client.get(f"/api/workspaces/{workspace_id}/projects/{project['id']}/datasets/{other_dataset['id']}/filter-preview/jobs/{job_id}")
    original_dataset = client.get(f"/api/workspaces/{workspace_id}/projects/{project['id']}/datasets/{dataset_record['id']}/filter-preview/jobs/{job_id}")

    assert unnormalized_retry.status_code == 409
    assert wrong_scope_retry.status_code == 409
    assert wrong_dataset.status_code == 404
    assert original_dataset.status_code == 404


def test_filter_preview_job_rejects_request_that_is_blank_after_trimming():
    client = TestClient(app)
    workspace_id = str(uuid4())
    company = client.post(f"/api/workspaces/{workspace_id}/companies", json={"name": "Filtre sınır şirketi"}).json()
    project = client.post(f"/api/workspaces/{workspace_id}/companies/{company['id']}/projects", json={"name": "Ekim"}).json()
    dataset_record = client.post(
        f"/api/imports?workspace_id={workspace_id}&project_id={project['id']}",
        files={"file": ("sales.csv", b"bolge,gelir\nAnkara,120\n", "text/csv")},
    ).json()["dataset"]

    response = client.post(
        f"/api/workspaces/{workspace_id}/projects/{project['id']}/datasets/{dataset_record['id']}/filter-preview/jobs",
        json={"request": "   "},
    )

    assert response.status_code == 422
