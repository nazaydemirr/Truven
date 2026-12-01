import json
import hashlib
from uuid import uuid4

import pytest
from fastapi import BackgroundTasks
from fastapi.testclient import TestClient

from app import main
from app.main import app
from app.services.imports import ImportRecord
from app.services.job_inputs import job_input_ref, save_job_input
from app.services.storage import InMemoryObjectStorage


def test_persistent_project_import_dispatches_to_redis_without_api_background_task(monkeypatch):
    queued = []
    monkeypatch.setattr(main, "PERSISTENT_IMPORT_WORKFLOW", object())
    monkeypatch.setattr(main, "RedisJobQueue", lambda _url: type("Queue", (), {"enqueue": lambda self, job_id: queued.append(job_id)})())
    background_tasks = BackgroundTasks()
    workflows = main.WorkflowRepository()
    job = workflows.create_job("workspace", [], current_step="import-uploaded")
    record = type("Record", (), {"filename": "sales.csv"})()

    main.dispatch_import_job(background_tasks, "workspace", "project", "sales.csv", b"date,revenue\n", record, workflows, job)

    assert queued == [job.id]
    assert background_tasks.tasks == []


def test_persistent_project_import_retry_returns_to_redis_queue(monkeypatch):
    storage = InMemoryObjectStorage()
    content = b"date,revenue\n2026-10-01,100\n"
    record = ImportRecord(
        id="import-1",
        workspace_id="workspace",
        filename="sales.csv",
        sha256=hashlib.sha256(content).hexdigest(),
        byte_size=len(content),
        storage_ref="raw/workspace/import-1/sales.csv",
        created_at="2026-10-18T12:00:00+00:00",
    )
    storage.put(record.storage_ref, content)
    workflows = main.WorkflowRepository()
    job = workflows.create_job("workspace", [], current_step="import-processing")
    workflows.transition(job.id, "RUNNING")
    workflows.fail(job.id, "WORKFLOW_TIMEOUT")
    save_job_input(
        storage,
        workspace_id="workspace",
        project_id="project",
        job_id=job.id,
        job_type="project-import",
        payload=record.__dict__,
    )
    queued = []

    class Projects:
        def get_project(self, _workspace_id, _project_id):
            return {"id": "project"}

    monkeypatch.setattr(main, "OBJECT_STORAGE", storage)
    monkeypatch.setattr(main, "REVIEW_WORKFLOWS", workflows)
    monkeypatch.setattr(main, "PERSISTENT_IMPORT_WORKFLOW", object())
    monkeypatch.setattr(main, "company_project_repository", lambda: Projects())
    monkeypatch.setattr(main, "project_workflow_jobs", lambda *_: [workflows.get(job.id)])
    monkeypatch.setattr(main, "RedisJobQueue", lambda _url: type("Queue", (), {"enqueue": lambda self, job_id: queued.append(job_id)})())

    response = TestClient(app).post("/api/workspaces/workspace/projects/project/jobs/{0}/retry".format(job.id))

    assert response.status_code == 202
    assert response.json()["state"] == "QUEUED"
    assert response.json()["retry_count"] == 1
    assert queued == [job.id]


def test_failed_project_import_reuses_processing_checkpoint_on_retry(monkeypatch, caplog):
    if main.PERSISTENT_COMPANY_PROJECTS is not None:
        pytest.skip("In-memory workflow contract test")
    storage = InMemoryObjectStorage()
    monkeypatch.setattr(main, "OBJECT_STORAGE", storage)
    original_save = main.save_import_job_result
    monkeypatch.setattr(main, "save_import_job_result", lambda *_: (_ for _ in ()).throw(ConnectionError("temporary")))
    client = TestClient(app)
    workspace_id = str(uuid4())
    company = client.post(f"/api/workspaces/{workspace_id}/companies", json={"name": "Import tekrar şirketi"}).json()
    project = client.post(f"/api/workspaces/{workspace_id}/companies/{company['id']}/projects", json={"name": "Ekim"}).json()

    with caplog.at_level("WARNING", logger="truven.api.imports"):
        started = client.post(
            f"/api/workspaces/{workspace_id}/projects/{project['id']}/imports/jobs",
            files={"file": ("sales.csv", b"tarih,gelir\n01.10.2026,100\n02.10.2026,140\n", "text/csv")},
        )
    job_id = started.json()["id"]
    envelope = json.loads(storage.get(job_input_ref(workspace_id, job_id)))
    failed = client.get(f"/api/workspaces/{workspace_id}/projects/{project['id']}/imports/jobs/{job_id}")
    first_dataset_ids = {item["id"] for item in client.get(f"/api/workspaces/{workspace_id}/projects/{project['id']}/datasets").json()["items"]}
    monkeypatch.setattr(main, "save_import_job_result", original_save)
    retried = client.post(f"/api/workspaces/{workspace_id}/projects/{project['id']}/jobs/{job_id}/retry")
    completed = client.get(f"/api/workspaces/{workspace_id}/projects/{project['id']}/imports/jobs/{job_id}")
    final_dataset_ids = {item["id"] for item in client.get(f"/api/workspaces/{workspace_id}/projects/{project['id']}/datasets").json()["items"]}

    assert started.status_code == 202
    assert envelope["job_type"] == "project-import"
    assert envelope["payload"]["filename"] == "sales.csv"
    assert failed.json()["state"] == "FAILED"
    assert failed.json()["retryable"] is True
    assert len(first_dataset_ids) == 1
    assert retried.status_code == 202
    assert retried.json()["id"] == job_id
    assert retried.json()["retry_count"] == 1
    assert completed.json()["state"] == "COMPLETED"
    assert completed.json()["result"]["submissions"][0]["dataset_id"] in first_dataset_ids
    assert final_dataset_ids == first_dataset_ids
    assert completed.json()["retryable"] is False
    warning = next(item for item in caplog.records if item.message == "import_result_persistence_failed")
    assert warning.workspace_id == workspace_id
    assert warning.job_id == job_id
    assert warning.error_type == "ConnectionError"
    assert "temporary" not in caplog.text


def test_project_import_retry_rejects_tampered_raw_storage_scope(monkeypatch):
    if main.PERSISTENT_COMPANY_PROJECTS is not None:
        pytest.skip("In-memory workflow contract test")
    storage = InMemoryObjectStorage()
    monkeypatch.setattr(main, "OBJECT_STORAGE", storage)
    monkeypatch.setattr(main, "save_import_job_result", lambda *_: (_ for _ in ()).throw(ConnectionError("temporary")))
    client = TestClient(app)
    workspace_id = str(uuid4())
    company = client.post(f"/api/workspaces/{workspace_id}/companies", json={"name": "Import kapsam şirketi"}).json()
    project = client.post(f"/api/workspaces/{workspace_id}/companies/{company['id']}/projects", json={"name": "Ekim"}).json()

    started = client.post(
        f"/api/workspaces/{workspace_id}/projects/{project['id']}/imports/jobs",
        files={"file": ("sales.csv", b"tarih,gelir\n01.10.2026,100\n", "text/csv")},
    )
    job_id = started.json()["id"]
    ref = job_input_ref(workspace_id, job_id)
    envelope = json.loads(storage.get(ref))
    envelope["payload"]["storage_ref"] = "raw/another-workspace/foreign/sales.csv"
    storage.put(ref, json.dumps(envelope).encode("utf-8"))

    retried = client.post(f"/api/workspaces/{workspace_id}/projects/{project['id']}/jobs/{job_id}/retry")
    current = client.get(f"/api/workspaces/{workspace_id}/projects/{project['id']}/imports/jobs/{job_id}")

    assert retried.status_code == 409
    assert current.status_code == 404
