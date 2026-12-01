from io import BytesIO
import json
import time
from zipfile import ZipFile

import pytest

from app.models.exports import ExportRepository
from app import main
from app.main import app
from app.services.export_artifacts import persist_export_artifact
from app.services.job_inputs import job_input_ref, save_job_input
from app.services.project_export_package import build_project_export_package
from app.services.storage import InMemoryObjectStorage
from app.worker.job_processing import ProjectExportPackageProcessingHandler
from fastapi import BackgroundTasks
from fastapi.testclient import TestClient
from uuid import uuid4


def test_project_package_contains_only_given_non_zip_outputs_and_a_manifest():
    storage = InMemoryObjectStorage()
    exports = ExportRepository()
    csv = persist_export_artifact(exports, storage, "ws_1", "project_1", "Satışlar — temiz veri", "CSV", b"ay,gelir\nEylul,120\n")
    pdf = persist_export_artifact(exports, storage, "ws_1", "project_1", "Satış kanıtı", "PDF", b"%PDF-demo")
    previous_zip = persist_export_artifact(exports, storage, "ws_1", "project_1", "Eski paket", "ZIP", b"PK-old")

    content = build_project_export_package([csv, pdf, previous_zip], storage)

    with ZipFile(BytesIO(content)) as archive:
        manifest = json.loads(archive.read("manifest.json"))
        assert manifest["format"] == "truven-project-export-package.v1"
        assert [item["name"] for item in manifest["files"]] == ["Satışlar — temiz veri", "Satış kanıtı"]
        assert archive.read(manifest["files"][0]["file"]) == b"ay,gelir\nEylul,120\n"
        assert archive.read(manifest["files"][1]["file"]) == b"%PDF-demo"


def test_project_package_does_not_silently_create_an_empty_zip():
    with pytest.raises(ValueError, match="pakete eklenecek"):
        build_project_export_package([], InMemoryObjectStorage())


def test_project_export_package_worker_resolves_canonical_name_before_execution():
    calls = []

    class Projects:
        def project_id_for_job(self, job_id):
            assert job_id == "job_package"
            return "project-1"

    handler = ProjectExportPackageProcessingHandler(
        Projects(),
        lambda job, project_id: "Eylül çıktı paketi" if job.workspace_id == "workspace" and project_id == "project-1" else None,
        lambda *args: calls.append(args),
    )
    job = type("Job", (), {"id": "job_package", "workspace_id": "workspace"})()

    handler(job)

    assert calls == [("workspace", "project-1", "Eylül çıktı paketi", job)]


def test_persistent_project_export_package_dispatches_to_redis_without_api_background_task(monkeypatch):
    queued = []
    monkeypatch.setattr(main, "PERSISTENT_IMPORT_WORKFLOW", object())
    monkeypatch.setattr(main, "RedisJobQueue", lambda _url: type("Queue", (), {"enqueue": lambda self, job_id: queued.append(job_id)})())
    background_tasks = BackgroundTasks()
    workflows = main.WorkflowRepository()
    job = workflows.create_job("workspace", [], current_step="export-package-planning")

    main.dispatch_project_export_package_job(
        background_tasks, "workspace", "project-1", "Eylül çıktı paketi", workflows, job
    )

    assert queued == [job.id]
    assert background_tasks.tasks == []


def test_persistent_project_export_package_retry_returns_to_redis_queue(monkeypatch):
    storage = InMemoryObjectStorage()
    workflows = main.WorkflowRepository()
    job = workflows.create_job("workspace", [], current_step="export-package-building")
    workflows.transition(job.id, "RUNNING")
    workflows.fail(job.id, "WORKFLOW_TIMEOUT")
    save_job_input(
        storage,
        workspace_id="workspace",
        project_id="project-1",
        job_id=job.id,
        job_type="project-export-package",
        payload={"name": "Eylül çıktı paketi"},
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

    response = TestClient(app).post(
        "/api/workspaces/workspace/projects/project-1/jobs/{0}/retry".format(job.id)
    )

    assert response.status_code == 202
    assert response.json()["state"] == "QUEUED"
    assert response.json()["retry_count"] == 1
    assert queued == [job.id]


def test_project_package_api_creates_a_downloadable_zip_for_only_the_selected_project(monkeypatch):
    storage = InMemoryObjectStorage()
    exports = ExportRepository()
    client = TestClient(app)
    workspace_id = str(uuid4())
    company = client.post(f"/api/workspaces/{workspace_id}/companies", json={"name": "Paket şirketi"}).json()
    project = client.post(f"/api/workspaces/{workspace_id}/companies/{company['id']}/projects", json={"name": "Eylül"}).json()
    other_project = client.post(f"/api/workspaces/{workspace_id}/companies/{company['id']}/projects", json={"name": "Ekim"}).json()
    source = persist_export_artifact(exports, storage, workspace_id, project["id"], "Eylül satışları — temiz veri", "CSV", b"ay,gelir\nEylul,120\n")
    persist_export_artifact(exports, storage, workspace_id, other_project["id"], "Ekim gizli veri", "CSV", b"ay,gelir\nEkim,999\n")
    monkeypatch.setattr(main, "PostgresExportRepository", lambda _engine: exports)
    monkeypatch.setattr(main, "OBJECT_STORAGE", storage)

    response = client.post(f"/api/workspaces/{workspace_id}/projects/{project['id']}/exports/project-package", json={"name": "Eylül çıktı paketi"})

    assert response.status_code == 201
    assert response.json()["export_type"] == "ZIP"
    download = client.get(f"/api/workspaces/{workspace_id}/projects/{project['id']}/exports/{response.json()['id']}/download")
    assert download.status_code == 200
    with ZipFile(BytesIO(download.content)) as archive:
        manifest = json.loads(archive.read("manifest.json"))
        assert [item["name"] for item in manifest["files"]] == [source.name]


def test_project_package_api_runs_as_background_job(monkeypatch):
    storage = InMemoryObjectStorage()
    exports = ExportRepository()
    client = TestClient(app)
    workspace_id = str(uuid4())
    company = client.post(f"/api/workspaces/{workspace_id}/companies", json={"name": "Paket şirketi"}).json()
    project = client.post(f"/api/workspaces/{workspace_id}/companies/{company['id']}/projects", json={"name": "Eylül"}).json()
    source = persist_export_artifact(exports, storage, workspace_id, project["id"], "Eylül satışları — temiz veri", "CSV", b"ay,gelir\nEylul,120\n")
    monkeypatch.setattr(main, "PostgresExportRepository", lambda _engine: exports)
    monkeypatch.setattr(main, "OBJECT_STORAGE", storage)

    response = client.post(f"/api/workspaces/{workspace_id}/projects/{project['id']}/exports/project-package/jobs", json={"name": "Eylül çıktı paketi"})

    assert response.status_code == 202
    job_id = response.json()["id"]
    payload = {}
    for _ in range(10):
        job_response = client.get(f"/api/workspaces/{workspace_id}/projects/{project['id']}/exports/project-package/jobs/{job_id}")
        payload = job_response.json()
        if payload["state"] == "COMPLETED":
            break
        time.sleep(0.01)
    assert payload["state"] == "COMPLETED"
    assert payload["current_step"] == "export-package-complete"
    assert payload["result"]["export_type"] == "ZIP"
    download = client.get(f"/api/workspaces/{workspace_id}/projects/{project['id']}/exports/{payload['result']['id']}/download")
    assert download.status_code == 200
    with ZipFile(BytesIO(download.content)) as archive:
        manifest = json.loads(archive.read("manifest.json"))
        assert [item["name"] for item in manifest["files"]] == [source.name]


def test_failed_project_package_reuses_export_metadata_on_retry(monkeypatch):
    if main.PERSISTENT_COMPANY_PROJECTS is not None:
        pytest.skip("In-memory workflow contract test")
    storage = InMemoryObjectStorage()
    exports = ExportRepository()
    monkeypatch.setattr(main, "OBJECT_STORAGE", storage)
    monkeypatch.setattr(main, "export_repository", lambda: exports)
    client = TestClient(app)
    workspace_id = str(uuid4())
    company = client.post(f"/api/workspaces/{workspace_id}/companies", json={"name": "Paket tekrar şirketi"}).json()
    project = client.post(f"/api/workspaces/{workspace_id}/companies/{company['id']}/projects", json={"name": "Ekim"}).json()
    persist_export_artifact(exports, storage, workspace_id, project["id"], "Ekim satışları", "CSV", b"ay,gelir\nEkim,240\n")
    original_save = main.save_project_export_package_result
    monkeypatch.setattr(main, "save_project_export_package_result", lambda *_: (_ for _ in ()).throw(ConnectionError("temporary")))

    started = client.post(
        f"/api/workspaces/{workspace_id}/projects/{project['id']}/exports/project-package/jobs",
        json={"name": "Ekim çıktı paketi"},
    )
    job_id = started.json()["id"]
    failed = client.get(f"/api/workspaces/{workspace_id}/projects/{project['id']}/exports/project-package/jobs/{job_id}")
    first_packages = [record for record in exports.list_for_project(workspace_id, project["id"]) if record.export_type == "ZIP"]
    monkeypatch.setattr(main, "save_project_export_package_result", original_save)
    monkeypatch.setattr(main, "build_project_export_package", lambda *_: (_ for _ in ()).throw(AssertionError("existing project package must be reused")))
    retried = client.post(f"/api/workspaces/{workspace_id}/projects/{project['id']}/jobs/{job_id}/retry")
    completed = client.get(f"/api/workspaces/{workspace_id}/projects/{project['id']}/exports/project-package/jobs/{job_id}")
    final_packages = [record for record in exports.list_for_project(workspace_id, project["id"]) if record.export_type == "ZIP"]

    assert started.status_code == 202
    assert failed.json()["state"] == "FAILED"
    assert failed.json()["retryable"] is True
    assert len(first_packages) == 1
    assert retried.status_code == 202
    assert retried.json()["id"] == job_id
    assert retried.json()["retry_count"] == 1
    assert completed.json()["state"] == "COMPLETED"
    assert completed.json()["result"]["id"] == first_packages[0].id
    assert final_packages == first_packages
    assert completed.json()["retryable"] is False


def test_project_package_retry_rejects_a_tampered_input_envelope(monkeypatch):
    if main.PERSISTENT_COMPANY_PROJECTS is not None:
        pytest.skip("In-memory workflow contract test")
    storage = InMemoryObjectStorage()
    exports = ExportRepository()
    monkeypatch.setattr(main, "OBJECT_STORAGE", storage)
    monkeypatch.setattr(main, "export_repository", lambda: exports)
    client = TestClient(app)
    workspace_id = str(uuid4())
    company = client.post(f"/api/workspaces/{workspace_id}/companies", json={"name": "Paket kapsam şirketi"}).json()
    project = client.post(f"/api/workspaces/{workspace_id}/companies/{company['id']}/projects", json={"name": "Kasım"}).json()
    persist_export_artifact(exports, storage, workspace_id, project["id"], "Kasım satışları", "CSV", b"ay,gelir\nKasim,300\n")
    monkeypatch.setattr(main, "save_project_export_package_result", lambda *_: (_ for _ in ()).throw(ConnectionError("temporary")))

    started = client.post(
        f"/api/workspaces/{workspace_id}/projects/{project['id']}/exports/project-package/jobs",
        json={"name": "Kasım çıktı paketi"},
    )
    job_id = started.json()["id"]
    envelope = json.loads(storage.get(job_input_ref(workspace_id, job_id)))
    envelope["payload"] = {"name": "Değiştirilmiş paket", "unexpected": "field"}
    storage.put(job_input_ref(workspace_id, job_id), json.dumps(envelope).encode("utf-8"))

    retried = client.post(f"/api/workspaces/{workspace_id}/projects/{project['id']}/jobs/{job_id}/retry")
    current = client.get(f"/api/workspaces/{workspace_id}/projects/{project['id']}/exports/project-package/jobs/{job_id}")

    assert retried.status_code == 409
    assert current.json()["state"] == "FAILED"
    assert current.json()["retryable"] is False
