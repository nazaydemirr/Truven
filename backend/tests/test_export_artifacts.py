from app.models.exports import ExportRepository
from app.models.datasets import DatasetVersion
from app.services.export_artifacts import persist_clean_version_export, persist_export_artifact
from app.services.data_engine import Dataset
from app.services.job_inputs import job_input_ref, save_job_input
from app.services.storage import InMemoryObjectStorage
from app import main
from app.main import app
from app.worker.job_processing import CleanVersionExportProcessingHandler, EvidencePdfProcessingHandler, SourceCleanOutputExportProcessingHandler, SourceGroupOutputExportProcessingHandler
from fastapi import BackgroundTasks
from fastapi.testclient import TestClient
from openpyxl import load_workbook
from io import BytesIO
from uuid import uuid4
import json
import pytest


def evidence_payload():
    return {
        "source": "Satış içgörüsü",
        "scope": "Bir aylık kapsam",
        "confidence": "Yüksek · 90",
        "limitations": "Nedensellik kanıtlanmaz.",
    }


def test_clean_version_export_worker_resolves_canonical_scope_before_execution():
    calls = []

    class Projects:
        def project_id_for_job(self, job_id):
            assert job_id == "job_clean_export"
            return "project-1"

    handler = CleanVersionExportProcessingHandler(
        Projects(),
        lambda job, project_id: ("dsv_clean", "XLSX", "Satış temiz veri") if job.workspace_id == "workspace" and project_id == "project-1" else None,
        lambda *args: calls.append(args),
    )
    job = type("Job", (), {"id": "job_clean_export", "workspace_id": "workspace"})()

    handler(job)

    assert calls == [("workspace", "project-1", "dsv_clean", "XLSX", "Satış temiz veri", job)]


def test_source_clean_output_export_worker_resolves_canonical_scope_before_execution():
    calls = []

    class Projects:
        def project_id_for_job(self, job_id):
            assert job_id == "job_source_export"
            return "project-1"

    handler = SourceCleanOutputExportProcessingHandler(
        Projects(),
        lambda job, project_id: ("dataset-1", "CSV", "Yorumlar temiz çıktı") if job.workspace_id == "workspace" and project_id == "project-1" else None,
        lambda *args: calls.append(args),
    )
    job = type("Job", (), {"id": "job_source_export", "workspace_id": "workspace"})()

    handler(job)

    assert calls == [("workspace", "project-1", "dataset-1", "CSV", "Yorumlar temiz çıktı", job)]


def test_source_group_output_export_worker_resolves_canonical_scope_before_execution():
    calls = []

    class Projects:
        def project_id_for_job(self, job_id):
            assert job_id == "job_source_group_export"
            return "project-1"

    handler = SourceGroupOutputExportProcessingHandler(
        Projects(),
        lambda job, project_id: ("TABLE", "XLSX", "Tablolar çalışma kitabı") if job.workspace_id == "workspace" and project_id == "project-1" else None,
        lambda *args: calls.append(args),
    )
    job = type("Job", (), {"id": "job_source_group_export", "workspace_id": "workspace"})()

    handler(job)

    assert calls == [("workspace", "project-1", "TABLE", "XLSX", "Tablolar çalışma kitabı", job)]


def test_persistent_source_group_output_export_dispatches_to_redis_without_api_background_task(monkeypatch):
    queued = []
    monkeypatch.setattr(main, "PERSISTENT_COMPANY_PROJECTS", object())
    monkeypatch.setattr(main, "RedisJobQueue", lambda _url: type("Queue", (), {"enqueue": lambda self, job_id: queued.append(job_id)})())
    background_tasks = BackgroundTasks()
    workflows = main.WorkflowRepository()
    job = workflows.create_job("workspace", [], current_step="source-group-export-planning")

    main.dispatch_project_source_group_output_export_job(
        background_tasks, "workspace", "project-1", "TABLE", "XLSX", "Tablolar çalışma kitabı", workflows, job
    )

    assert queued == [job.id]
    assert background_tasks.tasks == []


def test_persistent_source_group_output_export_retry_returns_to_redis_queue(monkeypatch):
    storage = InMemoryObjectStorage()
    workflows = main.WorkflowRepository()
    job = workflows.create_job("workspace", [], current_step="source-group-export-rendering")
    workflows.transition(job.id, "RUNNING")
    workflows.fail(job.id, "WORKFLOW_TIMEOUT")
    save_job_input(
        storage,
        workspace_id="workspace",
        project_id="project-1",
        job_id=job.id,
        job_type="source-group-output-export",
        payload={"source_type": "TABLE", "export_type": "XLSX", "name": "Tablolar çalışma kitabı"},
    )
    queued = []

    class Projects:
        def get_project(self, _workspace_id, _project_id):
            return {"id": "project-1"}

    monkeypatch.setattr(main, "OBJECT_STORAGE", storage)
    monkeypatch.setattr(main, "REVIEW_WORKFLOWS", workflows)
    monkeypatch.setattr(main, "PERSISTENT_COMPANY_PROJECTS", type("Projects", (), {"engine": object()})())
    monkeypatch.setattr(main, "PostgresWorkflowRepository", lambda _engine: workflows)
    monkeypatch.setattr(main, "company_project_repository", lambda: Projects())
    monkeypatch.setattr(main, "project_workflow_job", lambda *_: workflows.get(job.id))
    monkeypatch.setattr(main, "RedisJobQueue", lambda _url: type("Queue", (), {"enqueue": lambda self, job_id: queued.append(job_id)})())

    response = TestClient(app).post(
        "/api/workspaces/workspace/projects/project-1/jobs/{0}/retry".format(job.id)
    )

    assert response.status_code == 202
    assert response.json()["state"] == "QUEUED"
    assert response.json()["retry_count"] == 1
    assert queued == [job.id]


def test_persistent_source_clean_output_export_dispatches_to_redis_without_api_background_task(monkeypatch):
    queued = []
    monkeypatch.setattr(main, "PERSISTENT_COMPANY_PROJECTS", object())
    monkeypatch.setattr(main, "RedisJobQueue", lambda _url: type("Queue", (), {"enqueue": lambda self, job_id: queued.append(job_id)})())
    background_tasks = BackgroundTasks()
    workflows = main.WorkflowRepository()
    job = workflows.create_job("workspace", ["dataset-1"], current_step="source-output-export-planning")

    main.dispatch_source_clean_output_export_job(
        background_tasks, "workspace", "project-1", "dataset-1", "CSV", "Yorumlar temiz çıktı", workflows, job
    )

    assert queued == [job.id]
    assert background_tasks.tasks == []


def test_persistent_source_clean_output_export_retry_returns_to_redis_queue(monkeypatch):
    storage = InMemoryObjectStorage()
    workflows = main.WorkflowRepository()
    job = workflows.create_job("workspace", ["dataset-1"], current_step="source-output-export-rendering")
    workflows.transition(job.id, "RUNNING")
    workflows.fail(job.id, "WORKFLOW_TIMEOUT")
    save_job_input(
        storage,
        workspace_id="workspace",
        project_id="project-1",
        job_id=job.id,
        job_type="source-clean-output-export",
        payload={"dataset_id": "dataset-1", "export_type": "CSV", "name": "Yorumlar temiz çıktı"},
    )
    dataset = Dataset("dataset-1", "Yorumlar", "workspace", ["image", "text", "confidence"], [{"image": "1", "text": "İyi hizmet", "confidence": "95"}], "hash", "now", [], [])
    dataset.project_id = "project-1"
    queued = []

    class Projects:
        def get_project(self, _workspace_id, _project_id):
            return {"id": "project-1"}

    monkeypatch.setitem(main.DATASETS, dataset.id, dataset)
    monkeypatch.setattr(main, "OBJECT_STORAGE", storage)
    monkeypatch.setattr(main, "REVIEW_WORKFLOWS", workflows)
    monkeypatch.setattr(main, "PERSISTENT_COMPANY_PROJECTS", type("Projects", (), {"engine": object()})())
    monkeypatch.setattr(main, "PostgresWorkflowRepository", lambda _engine: workflows)
    monkeypatch.setattr(main, "company_project_repository", lambda: Projects())
    monkeypatch.setattr(main, "project_workflow_job", lambda *_: workflows.get(job.id))
    monkeypatch.setattr(main, "RedisJobQueue", lambda _url: type("Queue", (), {"enqueue": lambda self, job_id: queued.append(job_id)})())

    response = TestClient(app).post(
        "/api/workspaces/workspace/projects/project-1/jobs/{0}/retry".format(job.id)
    )

    assert response.status_code == 202
    assert response.json()["state"] == "QUEUED"
    assert response.json()["retry_count"] == 1
    assert queued == [job.id]


def test_persistent_clean_version_export_dispatches_to_redis_without_api_background_task(monkeypatch):
    queued = []
    monkeypatch.setattr(main, "PERSISTENT_COMPANY_PROJECTS", object())
    monkeypatch.setattr(main, "RedisJobQueue", lambda _url: type("Queue", (), {"enqueue": lambda self, job_id: queued.append(job_id)})())
    background_tasks = BackgroundTasks()
    workflows = main.WorkflowRepository()
    job = workflows.create_job("workspace", ["dsv_clean"], current_step="clean-export-planning")

    main.dispatch_clean_version_export_job(
        background_tasks, "workspace", "project-1", "dsv_clean", "CSV", "Satış temiz veri", workflows, job
    )

    assert queued == [job.id]
    assert background_tasks.tasks == []


def test_persistent_clean_version_export_retry_returns_to_redis_queue(monkeypatch):
    class Datasets:
        def get_version_for_project(self, _workspace_id, _project_id, version_id):
            assert version_id == "dsv_clean"
            return DatasetVersion(version_id, "ds_1", "clean/workspace/ds_1/job.csv", 1, "dsv_raw", "cleaning.v1", "job:cleaning.v1", "2026-10-20T00:00:00+00:00")

    storage = InMemoryObjectStorage()
    workflows = main.WorkflowRepository()
    job = workflows.create_job("workspace", ["dsv_clean"], current_step="clean-export-rendering")
    workflows.transition(job.id, "RUNNING")
    workflows.fail(job.id, "WORKFLOW_TIMEOUT")
    save_job_input(
        storage,
        workspace_id="workspace",
        project_id="project-1",
        job_id=job.id,
        job_type="clean-version-export",
        payload={"dataset_version_id": "dsv_clean", "export_type": "CSV", "name": "Satış temiz veri"},
    )
    queued = []

    class Projects:
        def get_project(self, _workspace_id, _project_id):
            return {"id": "project-1"}

    monkeypatch.setattr(main, "OBJECT_STORAGE", storage)
    monkeypatch.setattr(main, "REVIEW_WORKFLOWS", workflows)
    monkeypatch.setattr(main, "PERSISTENT_IMPORT_WORKFLOW", type("Workflow", (), {"_datasets": Datasets()})())
    monkeypatch.setattr(main, "PERSISTENT_COMPANY_PROJECTS", type("Projects", (), {"engine": object()})())
    monkeypatch.setattr(main, "PostgresWorkflowRepository", lambda _engine: workflows)
    monkeypatch.setattr(main, "company_project_repository", lambda: Projects())
    monkeypatch.setattr(main, "project_workflow_job", lambda *_: workflows.get(job.id))
    monkeypatch.setattr(main, "RedisJobQueue", lambda _url: type("Queue", (), {"enqueue": lambda self, job_id: queued.append(job_id)})())

    response = TestClient(app).post(
        "/api/workspaces/workspace/projects/project-1/jobs/{0}/retry".format(job.id)
    )

    assert response.status_code == 202
    assert response.json()["state"] == "QUEUED"
    assert response.json()["retry_count"] == 1
    assert queued == [job.id]


def test_evidence_pdf_worker_resolves_canonical_payload_before_execution():
    calls = []

    class Projects:
        def project_id_for_job(self, job_id):
            assert job_id == "job_evidence_pdf"
            return "project-1"

    handler = EvidencePdfProcessingHandler(
        Projects(),
        lambda job, project_id: ("Kanıt raporu", evidence_payload()) if job.workspace_id == "workspace" and project_id == "project-1" else None,
        lambda *args: calls.append(args),
    )
    job = type("Job", (), {"id": "job_evidence_pdf", "workspace_id": "workspace"})()

    handler(job)

    assert calls == [("workspace", "project-1", "Kanıt raporu", evidence_payload(), job)]


def test_persistent_evidence_pdf_dispatches_to_redis_without_api_background_task(monkeypatch):
    queued = []
    monkeypatch.setattr(main, "PERSISTENT_IMPORT_WORKFLOW", object())
    monkeypatch.setattr(main, "RedisJobQueue", lambda _url: type("Queue", (), {"enqueue": lambda self, job_id: queued.append(job_id)})())
    background_tasks = BackgroundTasks()
    workflows = main.WorkflowRepository()
    job = workflows.create_job("workspace", [], current_step="evidence-pdf-planning")

    main.dispatch_evidence_pdf_export_job(
        background_tasks, "workspace", "project-1", "Kanıt raporu", evidence_payload(), workflows, job
    )

    assert queued == [job.id]
    assert background_tasks.tasks == []


def test_persistent_evidence_pdf_retry_returns_to_redis_queue(monkeypatch):
    storage = InMemoryObjectStorage()
    workflows = main.WorkflowRepository()
    job = workflows.create_job("workspace", [], current_step="evidence-pdf-rendering")
    workflows.transition(job.id, "RUNNING")
    workflows.fail(job.id, "WORKFLOW_TIMEOUT")
    save_job_input(
        storage,
        workspace_id="workspace",
        project_id="project-1",
        job_id=job.id,
        job_type="evidence-pdf",
        payload={"name": "Kanıt raporu", "evidence": evidence_payload()},
    )
    queued = []

    class Projects:
        def get_project(self, _workspace_id, _project_id):
            return {"id": "project-1"}

    monkeypatch.setattr(main, "OBJECT_STORAGE", storage)
    monkeypatch.setattr(main, "REVIEW_WORKFLOWS", workflows)
    monkeypatch.setattr(main, "PERSISTENT_IMPORT_WORKFLOW", object())
    monkeypatch.setattr(main, "company_project_repository", lambda: Projects())
    monkeypatch.setattr(main, "project_workflow_job", lambda *_: workflows.get(job.id))
    monkeypatch.setattr(main, "RedisJobQueue", lambda _url: type("Queue", (), {"enqueue": lambda self, job_id: queued.append(job_id)})())

    response = TestClient(app).post(
        "/api/workspaces/workspace/projects/project-1/jobs/{0}/retry".format(job.id)
    )

    assert response.status_code == 202
    assert response.json()["state"] == "QUEUED"
    assert response.json()["retry_count"] == 1
    assert queued == [job.id]


def test_persist_export_artifact_writes_storage_and_project_scoped_record():
    storage = InMemoryObjectStorage()
    exports = ExportRepository()
    record = persist_export_artifact(exports, storage, "ws_1", "prj_1", "Satış raporu", "PDF", b"%PDF-test")

    assert record.state == "COMPLETED"
    assert storage.get(record.storage_ref) == b"%PDF-test"
    assert exports.list_for_project("ws_1", "prj_1") == [record]


def test_persist_export_artifact_reuses_metadata_for_an_explicit_job_storage_ref():
    storage = InMemoryObjectStorage()
    exports = ExportRepository()
    storage_ref = "exports/ws_1/prj_1/jobs/job_1/manager-report.pdf"

    first = persist_export_artifact(exports, storage, "ws_1", "prj_1", "Yönetici raporu", "PDF", b"%PDF-first", storage_ref=storage_ref)
    retried = persist_export_artifact(exports, storage, "ws_1", "prj_1", "Yönetici raporu", "PDF", b"%PDF-retry", storage_ref=storage_ref)

    assert retried.id == first.id
    assert storage.get(storage_ref) == b"%PDF-first"
    assert exports.list_for_project("ws_1", "prj_1") == [first]


def test_clean_version_csv_export_writes_a_project_scoped_artifact_and_metadata():
    storage = InMemoryObjectStorage()
    exports = ExportRepository()
    clean_version = DatasetVersion("dsv_clean", "ds_1", "clean/ws_1/ds_1/job_1.csv", 1, "dsv_raw", "cleaning.v1", "job_1:cleaning.v1", "2026-08-16T00:00:00+00:00")
    storage.put(clean_version.storage_ref, b"id,sales\n1,120\n")

    record = persist_clean_version_export(exports, storage, "ws_1", "prj_1", "sales-clean", "CSV", clean_version)

    assert record.export_type == "CSV"
    assert record.state == "COMPLETED"
    assert storage.get(record.storage_ref) == b"id,sales\r\n1,120\r\n"
    assert exports.list_for_project("ws_1", "prj_1") == [record]


def test_clean_version_xlsx_export_writes_a_project_scoped_artifact_and_metadata():
    storage = InMemoryObjectStorage()
    exports = ExportRepository()
    clean_version = DatasetVersion("dsv_clean", "ds_1", "clean/ws_1/ds_1/job_1.csv", 1, "dsv_raw", "cleaning.v1", "job_1:cleaning.v1", "2026-08-16T00:00:00+00:00")
    storage.put(clean_version.storage_ref, b"id,sales\n1,120\n")

    record = persist_clean_version_export(exports, storage, "ws_1", "prj_1", "sales-clean", "XLSX", clean_version)

    assert record.export_type == "XLSX"
    assert list(load_workbook(BytesIO(storage.get(record.storage_ref)), read_only=True).active.values) == [("id", "sales"), ("1", "120")]


def test_evidence_pdf_export_api_creates_a_project_scoped_artifact():
    client = TestClient(app)
    workspace_id = str(uuid4())
    company = client.post(f"/api/workspaces/{workspace_id}/companies", json={"name": "Export şirketi"}).json()
    project = client.post(f"/api/workspaces/{workspace_id}/companies/{company['id']}/projects", json={"name": "Satış"}).json()
    response = client.post(f"/api/workspaces/{workspace_id}/projects/{project['id']}/exports/evidence-pdf", json={"name": "Satış kanıtı", "evidence": {"source": "sales", "scope": "1 hafta", "confidence": "HIGH", "limitations": "Nedensellik yok"}})

    assert response.status_code == 201
    assert response.json()["export_type"] == "PDF"
    download = client.get(f"/api/workspaces/{workspace_id}/projects/{project['id']}/exports/{response.json()['id']}/download")
    assert download.status_code == 200
    assert download.content.startswith(b"%PDF")


def test_evidence_pdf_export_api_can_run_as_background_job():
    client = TestClient(app)
    workspace_id = str(uuid4())
    company = client.post(f"/api/workspaces/{workspace_id}/companies", json={"name": "Async export şirketi"}).json()
    project = client.post(f"/api/workspaces/{workspace_id}/companies/{company['id']}/projects", json={"name": "Satış"}).json()

    started = client.post(
        f"/api/workspaces/{workspace_id}/projects/{project['id']}/exports/evidence-pdf/jobs",
        json={"name": "Satış kanıtı", "evidence": {"source": "sales", "scope": "1 hafta", "confidence": "HIGH", "limitations": "Nedensellik yok"}},
    )
    current = client.get(f"/api/workspaces/{workspace_id}/projects/{project['id']}/exports/evidence-pdf/jobs/{started.json()['id']}")

    assert started.status_code == 202
    assert started.json()["current_step"] == "evidence-pdf-planning"
    assert current.status_code == 200
    assert current.json()["state"] == "COMPLETED"
    assert current.json()["current_step"] == "evidence-pdf-complete"
    assert current.json()["result"]["export_type"] == "PDF"
    download = client.get(f"/api/workspaces/{workspace_id}/projects/{project['id']}/exports/{current.json()['result']['id']}/download")
    assert download.status_code == 200
    assert download.content.startswith(b"%PDF")


def test_failed_evidence_pdf_reuses_export_metadata_on_retry(monkeypatch):
    if main.PERSISTENT_COMPANY_PROJECTS is not None:
        pytest.skip("In-memory workflow contract test")
    storage = InMemoryObjectStorage()
    monkeypatch.setattr(main, "OBJECT_STORAGE", storage)
    client = TestClient(app)
    workspace_id = str(uuid4())
    company = client.post(f"/api/workspaces/{workspace_id}/companies", json={"name": "Kanıt tekrar şirketi"}).json()
    project = client.post(f"/api/workspaces/{workspace_id}/companies/{company['id']}/projects", json={"name": "Kanıt"}).json()
    original_save = main.save_evidence_pdf_export_result
    monkeypatch.setattr(main, "save_evidence_pdf_export_result", lambda *_: (_ for _ in ()).throw(ConnectionError("temporary")))

    started = client.post(
        f"/api/workspaces/{workspace_id}/projects/{project['id']}/exports/evidence-pdf/jobs",
        json={"name": "Kanıt raporu", "evidence": {"source": "Satış içgörüsü", "scope": "Bir aylık kapsam", "confidence": "Yüksek · 90", "limitations": "Nedensellik kanıtlanmaz."}},
    )
    job_id = started.json()["id"]
    failed = client.get(f"/api/workspaces/{workspace_id}/projects/{project['id']}/exports/evidence-pdf/jobs/{job_id}")
    first_exports = main.export_repository().list_for_project(workspace_id, project["id"])
    monkeypatch.setattr(main, "save_evidence_pdf_export_result", original_save)
    monkeypatch.setattr(main, "render_evidence_pdf", lambda *_: (_ for _ in ()).throw(AssertionError("existing evidence PDF must be reused")))
    retried = client.post(f"/api/workspaces/{workspace_id}/projects/{project['id']}/jobs/{job_id}/retry")
    completed = client.get(f"/api/workspaces/{workspace_id}/projects/{project['id']}/exports/evidence-pdf/jobs/{job_id}")
    final_exports = main.export_repository().list_for_project(workspace_id, project["id"])

    assert started.status_code == 202
    assert failed.json()["state"] == "FAILED"
    assert failed.json()["retryable"] is True
    assert len(first_exports) == 1
    assert retried.status_code == 202
    assert retried.json()["id"] == job_id
    assert completed.json()["state"] == "COMPLETED"
    assert completed.json()["result"]["id"] == first_exports[0].id
    assert final_exports == first_exports


def test_evidence_pdf_rejects_unbounded_or_extra_fields_before_queueing():
    client = TestClient(app)
    workspace_id = str(uuid4())
    company = client.post(f"/api/workspaces/{workspace_id}/companies", json={"name": "Kanıt sınır şirketi"}).json()
    project = client.post(f"/api/workspaces/{workspace_id}/companies/{company['id']}/projects", json={"name": "Kanıt"}).json()

    extra = client.post(
        f"/api/workspaces/{workspace_id}/projects/{project['id']}/exports/evidence-pdf/jobs",
        json={"name": "Kanıt raporu", "evidence": {"source": "Satış", "scope": "Bir ay", "confidence": "Yüksek", "limitations": "Sınırlı", "raw_rows": "gizli"}},
    )
    oversized = client.post(
        f"/api/workspaces/{workspace_id}/projects/{project['id']}/exports/evidence-pdf/jobs",
        json={"name": "Kanıt raporu", "evidence": {"source": "Satış", "scope": "x" * 4001, "confidence": "Yüksek", "limitations": "Sınırlı"}},
    )

    assert extra.status_code == 422
    assert oversized.status_code == 422


def test_project_source_group_output_export_can_run_as_background_job():
    client = TestClient(app)
    workspace_id = str(uuid4())
    company = client.post(f"/api/workspaces/{workspace_id}/companies", json={"name": "Kaynak grubu şirketi"}).json()
    project = client.post(f"/api/workspaces/{workspace_id}/companies/{company['id']}/projects", json={"name": "Kaynak grubu"}).json()
    client.post(
        f"/api/imports?workspace_id={workspace_id}&project_id={project['id']}",
        files={"file": ("sales.csv", b"tarih,gelir\n01.09.2026,100\n02.09.2026,120\n", "text/csv")},
    )

    started = client.post(
        f"/api/workspaces/{workspace_id}/projects/{project['id']}/source-groups/TABLE/structured-output/exports/CSV/jobs",
        json={"name": "Tablolar islenebilir cikti"},
    )
    current = client.get(f"/api/workspaces/{workspace_id}/projects/{project['id']}/source-groups/TABLE/structured-output/exports/CSV/jobs/{started.json()['id']}")

    assert started.status_code == 202
    assert started.json()["current_step"] == "source-group-export-planning"
    assert current.status_code == 200
    assert current.json()["state"] == "COMPLETED"
    assert current.json()["current_step"] == "source-group-export-complete"
    assert current.json()["result"]["export_type"] == "CSV"
    download = client.get(f"/api/workspaces/{workspace_id}/projects/{project['id']}/exports/{current.json()['result']['id']}/download")
    assert download.status_code == 200
    assert b"sales,01.09.2026,100" in download.content


def test_failed_source_group_output_export_reuses_metadata_on_retry(monkeypatch):
    if main.PERSISTENT_COMPANY_PROJECTS is not None:
        pytest.skip("In-memory workflow contract test")
    storage = InMemoryObjectStorage()
    exports = ExportRepository()
    monkeypatch.setattr(main, "OBJECT_STORAGE", storage)
    monkeypatch.setattr(main, "export_repository", lambda: exports)
    client = TestClient(app)
    workspace_id = str(uuid4())
    company = client.post(f"/api/workspaces/{workspace_id}/companies", json={"name": "Kaynak grubu tekrar şirketi"}).json()
    project = client.post(f"/api/workspaces/{workspace_id}/companies/{company['id']}/projects", json={"name": "Tablolar"}).json()
    client.post(
        f"/api/imports?workspace_id={workspace_id}&project_id={project['id']}",
        files={"file": ("sales-retry.csv", b"tarih,gelir\n01.10.2026,180\n", "text/csv")},
    )
    original_save = main.save_source_output_export_result
    monkeypatch.setattr(main, "save_source_output_export_result", lambda *_: (_ for _ in ()).throw(ConnectionError("temporary")))

    started = client.post(
        f"/api/workspaces/{workspace_id}/projects/{project['id']}/source-groups/TABLE/structured-output/exports/CSV/jobs",
        json={"name": "Tablolar temiz çıktı"},
    )
    job_id = started.json()["id"]
    failed = client.get(f"/api/workspaces/{workspace_id}/projects/{project['id']}/source-groups/TABLE/structured-output/exports/CSV/jobs/{job_id}")
    first_exports = exports.list_for_project(workspace_id, project["id"])
    monkeypatch.setattr(main, "save_source_output_export_result", original_save)
    monkeypatch.setattr(main, "build_project_source_group_output", lambda *_: (_ for _ in ()).throw(AssertionError("existing source group output must be reused")))
    retried = client.post(f"/api/workspaces/{workspace_id}/projects/{project['id']}/jobs/{job_id}/retry")
    completed = client.get(f"/api/workspaces/{workspace_id}/projects/{project['id']}/source-groups/TABLE/structured-output/exports/CSV/jobs/{job_id}")
    final_exports = exports.list_for_project(workspace_id, project["id"])

    assert started.status_code == 202
    assert failed.json()["state"] == "FAILED"
    assert failed.json()["retryable"] is True
    assert len(first_exports) == 1
    assert retried.status_code == 202
    assert retried.json()["id"] == job_id
    assert retried.json()["retry_count"] == 1
    assert completed.json()["state"] == "COMPLETED"
    assert completed.json()["result"]["id"] == first_exports[0].id
    assert final_exports == first_exports
    assert completed.json()["retryable"] is False


def test_source_group_output_export_rejects_tampered_or_mismatched_scope(monkeypatch):
    if main.PERSISTENT_COMPANY_PROJECTS is not None:
        pytest.skip("In-memory workflow contract test")
    storage = InMemoryObjectStorage()
    exports = ExportRepository()
    monkeypatch.setattr(main, "OBJECT_STORAGE", storage)
    monkeypatch.setattr(main, "export_repository", lambda: exports)
    client = TestClient(app)
    workspace_id = str(uuid4())
    company = client.post(f"/api/workspaces/{workspace_id}/companies", json={"name": "Kaynak grubu kapsam şirketi"}).json()
    project = client.post(f"/api/workspaces/{workspace_id}/companies/{company['id']}/projects", json={"name": "Tablolar"}).json()
    client.post(
        f"/api/imports?workspace_id={workspace_id}&project_id={project['id']}",
        files={"file": ("sales-scope.csv", b"tarih,gelir\n01.11.2026,220\n", "text/csv")},
    )
    monkeypatch.setattr(main, "save_source_output_export_result", lambda *_: (_ for _ in ()).throw(ConnectionError("temporary")))

    started = client.post(
        f"/api/workspaces/{workspace_id}/projects/{project['id']}/source-groups/TABLE/structured-output/exports/XLSX/jobs",
        json={"name": "Tablolar çalışma kitabı"},
    )
    job_id = started.json()["id"]
    envelope = json.loads(storage.get(job_input_ref(workspace_id, job_id)))
    envelope["payload"]["unexpected"] = "field"
    storage.put(job_input_ref(workspace_id, job_id), json.dumps(envelope).encode("utf-8"))

    retried = client.post(f"/api/workspaces/{workspace_id}/projects/{project['id']}/jobs/{job_id}/retry")
    wrong_source_type = client.get(f"/api/workspaces/{workspace_id}/projects/{project['id']}/source-groups/DOCUMENT/structured-output/exports/XLSX/jobs/{job_id}")
    wrong_format = client.get(f"/api/workspaces/{workspace_id}/projects/{project['id']}/source-groups/TABLE/structured-output/exports/CSV/jobs/{job_id}")

    assert retried.status_code == 409
    assert wrong_source_type.status_code == 404
    assert wrong_format.status_code == 404


def test_failed_source_clean_output_export_reuses_metadata_on_retry(monkeypatch):
    if main.PERSISTENT_COMPANY_PROJECTS is not None:
        pytest.skip("In-memory workflow contract test")
    storage = InMemoryObjectStorage()
    exports = ExportRepository()
    monkeypatch.setattr(main, "OBJECT_STORAGE", storage)
    monkeypatch.setattr(main, "export_repository", lambda: exports)
    client = TestClient(app)
    workspace_id = str(uuid4())
    company = client.post(f"/api/workspaces/{workspace_id}/companies", json={"name": "Kaynak çıktı tekrar şirketi"}).json()
    project = client.post(f"/api/workspaces/{workspace_id}/companies/{company['id']}/projects", json={"name": "Yorumlar"}).json()
    dataset_id = "source_retry_{0}".format(uuid4().hex)
    dataset = Dataset(dataset_id, "Müşteri yorumları", workspace_id, ["image", "text", "confidence"], [{"image": "1", "text": "Teslimat yavaştı.\nDestek iyiydi.", "confidence": "92"}], "hash", "now", [], [])
    dataset.project_id = project["id"]
    main.DATASETS[dataset_id] = dataset
    original_save = main.save_source_output_export_result
    monkeypatch.setattr(main, "save_source_output_export_result", lambda *_: (_ for _ in ()).throw(ConnectionError("temporary")))

    started = client.post(
        f"/api/workspaces/{workspace_id}/projects/{project['id']}/datasets/{dataset_id}/source-clean-output/exports/CSV/jobs",
        json={"name": "Yorumlar temiz çıktı"},
    )
    job_id = started.json()["id"]
    failed = client.get(f"/api/workspaces/{workspace_id}/projects/{project['id']}/datasets/{dataset_id}/source-clean-output/exports/CSV/jobs/{job_id}")
    first_exports = exports.list_for_project(workspace_id, project["id"])
    monkeypatch.setattr(main, "save_source_output_export_result", original_save)
    monkeypatch.setattr(main, "build_source_clean_output", lambda *_: (_ for _ in ()).throw(AssertionError("existing source output must be reused")))
    retried = client.post(f"/api/workspaces/{workspace_id}/projects/{project['id']}/jobs/{job_id}/retry")
    completed = client.get(f"/api/workspaces/{workspace_id}/projects/{project['id']}/datasets/{dataset_id}/source-clean-output/exports/CSV/jobs/{job_id}")
    final_exports = exports.list_for_project(workspace_id, project["id"])

    assert started.status_code == 202
    assert failed.json()["state"] == "FAILED"
    assert failed.json()["retryable"] is True
    assert len(first_exports) == 1
    assert retried.status_code == 202
    assert retried.json()["id"] == job_id
    assert retried.json()["retry_count"] == 1
    assert completed.json()["state"] == "COMPLETED"
    assert completed.json()["result"]["id"] == first_exports[0].id
    assert final_exports == first_exports
    assert completed.json()["retryable"] is False


def test_source_clean_output_export_rejects_tampered_dataset_scope(monkeypatch):
    if main.PERSISTENT_COMPANY_PROJECTS is not None:
        pytest.skip("In-memory workflow contract test")
    storage = InMemoryObjectStorage()
    monkeypatch.setattr(main, "OBJECT_STORAGE", storage)
    monkeypatch.setattr(main, "export_repository", lambda: ExportRepository())
    client = TestClient(app)
    workspace_id = str(uuid4())
    company = client.post(f"/api/workspaces/{workspace_id}/companies", json={"name": "Kaynak çıktı kapsam şirketi"}).json()
    project = client.post(f"/api/workspaces/{workspace_id}/companies/{company['id']}/projects", json={"name": "Belgeler"}).json()
    dataset_id = "source_scope_{0}".format(uuid4().hex)
    dataset = Dataset(dataset_id, "Toplantı notları", workspace_id, ["page", "text"], [{"page": "1", "text": "Karar metni"}], "hash", "now", [], [])
    dataset.project_id = project["id"]
    main.DATASETS[dataset_id] = dataset
    monkeypatch.setattr(main, "save_source_output_export_result", lambda *_: (_ for _ in ()).throw(ConnectionError("temporary")))

    started = client.post(
        f"/api/workspaces/{workspace_id}/projects/{project['id']}/datasets/{dataset_id}/source-clean-output/exports/XLSX/jobs",
        json={"name": "Toplantı notları temiz çıktı"},
    )
    job_id = started.json()["id"]
    envelope = json.loads(storage.get(job_input_ref(workspace_id, job_id)))
    envelope["payload"]["dataset_id"] = "another-dataset"
    storage.put(job_input_ref(workspace_id, job_id), json.dumps(envelope).encode("utf-8"))

    retried = client.post(f"/api/workspaces/{workspace_id}/projects/{project['id']}/jobs/{job_id}/retry")
    wrong_dataset = client.get(f"/api/workspaces/{workspace_id}/projects/{project['id']}/datasets/another-dataset/source-clean-output/exports/XLSX/jobs/{job_id}")
    wrong_format = client.get(f"/api/workspaces/{workspace_id}/projects/{project['id']}/datasets/{dataset_id}/source-clean-output/exports/CSV/jobs/{job_id}")

    assert retried.status_code == 409
    assert wrong_dataset.status_code == 404
    assert wrong_format.status_code == 404


def test_clean_version_export_api_creates_and_downloads_a_project_scoped_csv(monkeypatch):
    class Datasets:
        def get_version_for_project(self, workspace_id, project_id, version_id):
            assert version_id == "dsv_clean"
            return DatasetVersion(version_id, "ds_1", "clean/ws_1/ds_1/job_1.csv", 1, "dsv_raw", "cleaning.v1", "job_1:cleaning.v1", "2026-08-16T00:00:00+00:00")

    client = TestClient(app)
    workspace_id = str(uuid4())
    company = client.post(f"/api/workspaces/{workspace_id}/companies", json={"name": "Export şirketi"}).json()
    project = client.post(f"/api/workspaces/{workspace_id}/companies/{company['id']}/projects", json={"name": "Satış"}).json()
    main.OBJECT_STORAGE.put("clean/ws_1/ds_1/job_1.csv", b"id,sales\n1,120\n")
    monkeypatch.setattr(main, "PERSISTENT_IMPORT_WORKFLOW", type("Workflow", (), {"_datasets": Datasets()})())
    monkeypatch.setattr(main, "transformation_repository", lambda: None)

    response = client.post(
        f"/api/workspaces/{workspace_id}/projects/{project['id']}/dataset-versions/dsv_clean/exports/CSV",
        json={"name": "Satış temiz veri"},
    )

    assert response.status_code == 201
    assert response.json()["export_type"] == "CSV"
    download = client.get(f"/api/workspaces/{workspace_id}/projects/{project['id']}/exports/{response.json()['id']}/download")
    assert download.status_code == 200
    assert download.content == b"id,sales\r\n1,120\r\n"


def test_clean_version_export_api_can_run_as_background_job(monkeypatch):
    class Datasets:
        def get_version_for_project(self, workspace_id, project_id, version_id):
            assert version_id == "dsv_clean"
            return DatasetVersion(version_id, "ds_1", "clean/ws_1/ds_1/job_1.csv", 1, "dsv_raw", "cleaning.v1", "job_1:cleaning.v1", "2026-08-16T00:00:00+00:00")

    client = TestClient(app)
    workspace_id = str(uuid4())
    company = client.post(f"/api/workspaces/{workspace_id}/companies", json={"name": "Async temiz export şirketi"}).json()
    project = client.post(f"/api/workspaces/{workspace_id}/companies/{company['id']}/projects", json={"name": "Satış"}).json()
    main.OBJECT_STORAGE.put("clean/ws_1/ds_1/job_1.csv", b"id,sales\n1,120\n")
    monkeypatch.setattr(main, "PERSISTENT_IMPORT_WORKFLOW", type("Workflow", (), {"_datasets": Datasets()})())
    monkeypatch.setattr(main, "transformation_repository", lambda: None)

    started = client.post(
        f"/api/workspaces/{workspace_id}/projects/{project['id']}/dataset-versions/dsv_clean/exports/CSV/jobs",
        json={"name": "Satış temiz veri"},
    )
    current = client.get(f"/api/workspaces/{workspace_id}/projects/{project['id']}/dataset-versions/dsv_clean/exports/CSV/jobs/{started.json()['id']}")

    assert started.status_code == 202
    assert started.json()["current_step"] == "clean-export-planning"
    assert current.status_code == 200
    assert current.json()["state"] == "COMPLETED"
    assert current.json()["current_step"] == "clean-export-complete"
    assert current.json()["result"]["export_type"] == "CSV"
    download = client.get(f"/api/workspaces/{workspace_id}/projects/{project['id']}/exports/{current.json()['result']['id']}/download")
    assert download.status_code == 200
    assert download.content == b"id,sales\r\n1,120\r\n"


def test_failed_clean_version_export_reuses_export_metadata_on_retry(monkeypatch):
    if main.PERSISTENT_COMPANY_PROJECTS is not None:
        pytest.skip("In-memory workflow contract test")

    class Datasets:
        def get_version_for_project(self, workspace_id, project_id, version_id):
            assert version_id == "dsv_clean_retry"
            return DatasetVersion(version_id, "ds_retry", "clean/ws_retry/ds_retry/job_1.csv", 1, "dsv_raw", "cleaning.v1", "job_1:cleaning.v1", "2026-10-16T00:00:00+00:00")

    storage = InMemoryObjectStorage()
    exports = ExportRepository()
    storage.put("clean/ws_retry/ds_retry/job_1.csv", b"id,sales\n1,180\n")
    monkeypatch.setattr(main, "OBJECT_STORAGE", storage)
    monkeypatch.setattr(main, "EXPORTS", exports)
    monkeypatch.setattr(main, "PERSISTENT_IMPORT_WORKFLOW", type("Workflow", (), {"_datasets": Datasets()})())
    monkeypatch.setattr(main, "transformation_repository", lambda: None)
    original_save = main.save_clean_version_export_result
    monkeypatch.setattr(main, "save_clean_version_export_result", lambda *_: (_ for _ in ()).throw(ConnectionError("temporary")))
    client = TestClient(app)
    workspace_id = str(uuid4())
    company = client.post(f"/api/workspaces/{workspace_id}/companies", json={"name": "Temiz export tekrar şirketi"}).json()
    project = client.post(f"/api/workspaces/{workspace_id}/companies/{company['id']}/projects", json={"name": "Satış"}).json()

    started = client.post(
        f"/api/workspaces/{workspace_id}/projects/{project['id']}/dataset-versions/dsv_clean_retry/exports/CSV/jobs",
        json={"name": "Satış temiz veri"},
    )
    job_id = started.json()["id"]
    failed = client.get(f"/api/workspaces/{workspace_id}/projects/{project['id']}/dataset-versions/dsv_clean_retry/exports/CSV/jobs/{job_id}")
    first_exports = exports.list_for_project(workspace_id, project["id"])
    monkeypatch.setattr(main, "save_clean_version_export_result", original_save)
    monkeypatch.setattr(main, "persist_clean_version_export", lambda *_args, **_kwargs: (_ for _ in ()).throw(AssertionError("existing clean export must be reused")))
    retried = client.post(f"/api/workspaces/{workspace_id}/projects/{project['id']}/jobs/{job_id}/retry")
    completed = client.get(f"/api/workspaces/{workspace_id}/projects/{project['id']}/dataset-versions/dsv_clean_retry/exports/CSV/jobs/{job_id}")
    final_exports = exports.list_for_project(workspace_id, project["id"])

    assert started.status_code == 202
    assert failed.json()["state"] == "FAILED"
    assert failed.json()["retryable"] is True
    assert len(first_exports) == 1
    assert retried.status_code == 202
    assert retried.json()["id"] == job_id
    assert retried.json()["retry_count"] == 1
    assert completed.json()["state"] == "COMPLETED"
    assert completed.json()["result"]["id"] == first_exports[0].id
    assert final_exports == first_exports
    assert completed.json()["retryable"] is False


def test_clean_version_export_retry_rejects_tampered_scope(monkeypatch):
    if main.PERSISTENT_COMPANY_PROJECTS is not None:
        pytest.skip("In-memory workflow contract test")

    class Datasets:
        def get_version_for_project(self, workspace_id, project_id, version_id):
            return DatasetVersion(version_id, "ds_scope", "clean/ws_scope/ds_scope/job_1.csv", 1, "dsv_raw", "cleaning.v1", "job_1:cleaning.v1", "2026-10-16T00:00:00+00:00")

    storage = InMemoryObjectStorage()
    storage.put("clean/ws_scope/ds_scope/job_1.csv", b"id,sales\n1,220\n")
    monkeypatch.setattr(main, "OBJECT_STORAGE", storage)
    monkeypatch.setattr(main, "EXPORTS", ExportRepository())
    monkeypatch.setattr(main, "PERSISTENT_IMPORT_WORKFLOW", type("Workflow", (), {"_datasets": Datasets()})())
    monkeypatch.setattr(main, "transformation_repository", lambda: None)
    monkeypatch.setattr(main, "save_clean_version_export_result", lambda *_: (_ for _ in ()).throw(ConnectionError("temporary")))
    client = TestClient(app)
    workspace_id = str(uuid4())
    company = client.post(f"/api/workspaces/{workspace_id}/companies", json={"name": "Temiz export kapsam şirketi"}).json()
    project = client.post(f"/api/workspaces/{workspace_id}/companies/{company['id']}/projects", json={"name": "Satış"}).json()

    started = client.post(
        f"/api/workspaces/{workspace_id}/projects/{project['id']}/dataset-versions/dsv_clean_scope/exports/XLSX/jobs",
        json={"name": "Satış çalışma kitabı"},
    )
    job_id = started.json()["id"]
    envelope = json.loads(storage.get(job_input_ref(workspace_id, job_id)))
    envelope["payload"]["dataset_version_id"] = "another-version"
    storage.put(job_input_ref(workspace_id, job_id), json.dumps(envelope).encode("utf-8"))

    retried = client.post(f"/api/workspaces/{workspace_id}/projects/{project['id']}/jobs/{job_id}/retry")
    mismatched_result = client.get(f"/api/workspaces/{workspace_id}/projects/{project['id']}/dataset-versions/another-version/exports/XLSX/jobs/{job_id}")

    assert retried.status_code == 409
    assert mismatched_result.status_code == 404


def test_project_clean_versions_api_returns_only_exportable_versions(monkeypatch):
    class Datasets:
        def list_clean_versions_for_project(self, workspace_id, project_id):
            assert workspace_id
            assert project_id
            return [DatasetVersion("dsv_clean", "ds_1", "clean/ws_1/ds_1/job_1.csv", 1, "dsv_raw", "cleaning.v1", "job_1:cleaning.v1", "2026-08-16T00:00:00+00:00")]

    client = TestClient(app)
    workspace_id = str(uuid4())
    company = client.post(f"/api/workspaces/{workspace_id}/companies", json={"name": "Clean export şirketi"}).json()
    project = client.post(f"/api/workspaces/{workspace_id}/companies/{company['id']}/projects", json={"name": "Satış"}).json()
    monkeypatch.setattr(main, "PERSISTENT_IMPORT_WORKFLOW", type("Workflow", (), {"_datasets": Datasets()})())

    response = client.get(f"/api/workspaces/{workspace_id}/projects/{project['id']}/clean-versions")

    assert response.status_code == 200
    assert response.json()["items"] == [{"id": "dsv_clean", "dataset_id": "ds_1", "dataset_name": "Veri seti", "row_count": 1, "created_at": "2026-08-16T00:00:00+00:00"}]


def test_excel_package_context_uses_only_selected_project_lineage(monkeypatch):
    clean_version = DatasetVersion("dsv_clean", "ds_1", "clean/ws_1/ds_1/job_1.csv", 1, "dsv_raw", "cleaning.v1", "job_1:cleaning.v1", "2026-08-16T00:00:00+00:00")

    class Datasets:
        def list_for_project(self, workspace_id, project_id):
            assert (workspace_id, project_id) == ("ws_1", "prj_1")
            return [type("Dataset", (), {"id": "ds_1", "name": "Eylül satışları"})()]

        def get_raw_version_for_project(self, workspace_id, project_id, dataset_id):
            assert (workspace_id, project_id, dataset_id) == ("ws_1", "prj_1", "ds_1")
            return DatasetVersion("dsv_raw", "ds_1", "raw/ws_1/sales.csv", 2, None, None, None, "2026-08-16T00:00:00+00:00")

    class Imports:
        def parse_metadata_for_version(self, version_id):
            assert version_id == "dsv_raw"
            return {"profile": {"columns": [{"name": "gelir", "semantic_type": "metric", "missing": 0}]}}

    class Transformations:
        def latest_for_version(self, version_id):
            assert version_id == "dsv_clean"
            return type("Transformation", (), {"parameters": {"changes": [{"type": "duplicate_removed", "count": 1, "reason_code": "DUPLICATE_RECORD"}]}})()

    monkeypatch.setattr(main, "PERSISTENT_IMPORT_REPOSITORY", Imports())
    monkeypatch.setattr(main, "transformation_repository", lambda: Transformations())

    metadata, transformations, name = main.clean_export_context(Datasets(), "ws_1", "prj_1", clean_version)

    assert name == "Eylül satışları"
    assert metadata["profile"]["columns"][0]["name"] == "gelir"
    assert transformations["changes"][0]["reason_code"] == "DUPLICATE_RECORD"
