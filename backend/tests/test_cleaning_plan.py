from app.services.cleaning_plan import build_cleaning_plan
from app.services.data_engine import parse_csv, assess_quality
from app.services.job_inputs import job_input_ref, save_job_input
from app.services.storage import InMemoryObjectStorage
from app.worker.job_processing import CleaningPlanProcessingHandler, LowRiskCleaningProcessingHandler
from app.worker.runner import WorkerRunner
from fastapi import BackgroundTasks
from fastapi.testclient import TestClient
from app import main
from app.main import app
from types import SimpleNamespace
from uuid import uuid4
import json
import pytest
import time


class CapturingJobQueue:
    def __init__(self):
        self.items = []

    def enqueue(self, job_id):
        self.items.append(job_id)

    def dequeue(self):
        return self.items.pop(0) if self.items else None


def install_cleaning_worker_queue(monkeypatch):
    queue = CapturingJobQueue()
    monkeypatch.setattr(main, "RedisJobQueue", lambda _url: queue)
    return queue


def run_cleaning_worker(queue):
    class Projects:
        def project_id_for_job(self, job_id):
            return main.ANALYSIS_PROJECTS[job_id]

    handler = LowRiskCleaningProcessingHandler(
        Projects(),
        main.low_risk_cleaning_job_input,
        lambda workspace_id, project_id, dataset_id, job: main.perform_low_risk_cleaning_plan_job(
            workspace_id, project_id, dataset_id, main.REVIEW_WORKFLOWS, job
        ),
    )
    return WorkerRunner(None).process_one_from_queue(queue, main.REVIEW_WORKFLOWS, handler)


def test_cleaning_plan_worker_resolves_scoped_input_before_execution():
    calls = []

    class Projects:
        def project_id_for_job(self, job_id):
            assert job_id == "job_cleaning_plan"
            return "project-1"

    handler = CleaningPlanProcessingHandler(
        Projects(),
        lambda job, project_id: "dataset-1" if job.workspace_id == "workspace" and project_id == "project-1" else None,
        lambda *args: calls.append(args),
    )
    job = type("Job", (), {"id": "job_cleaning_plan", "workspace_id": "workspace"})()

    handler(job)

    assert calls == [("workspace", "project-1", "dataset-1", job)]


def test_persistent_cleaning_plan_dispatches_to_redis_without_api_background_task(monkeypatch):
    queued = []
    monkeypatch.setattr(main, "PERSISTENT_IMPORT_WORKFLOW", object())
    monkeypatch.setattr(main, "RedisJobQueue", lambda _url: type("Queue", (), {"enqueue": lambda self, job_id: queued.append(job_id)})())
    background_tasks = BackgroundTasks()
    workflows = main.WorkflowRepository()
    job = workflows.create_job("workspace", ["dataset-1"], current_step="cleaning-plan-planning")

    main.dispatch_project_cleaning_plan_job(background_tasks, "workspace", "project-1", "dataset-1", workflows, job)

    assert queued == [job.id]
    assert background_tasks.tasks == []


def test_persistent_cleaning_plan_retry_returns_to_redis_queue(monkeypatch):
    storage = InMemoryObjectStorage()
    workflows = main.WorkflowRepository()
    job = workflows.create_job("workspace", ["dataset-1"], current_step="cleaning-plan-fields")
    workflows.transition(job.id, "RUNNING")
    workflows.fail(job.id, "WORKFLOW_TIMEOUT")
    save_job_input(
        storage,
        workspace_id="workspace",
        project_id="project-1",
        job_id=job.id,
        job_type="cleaning-plan",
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


def test_low_risk_cleaning_worker_resolves_scoped_input_before_execution():
    calls = []

    class Projects:
        def project_id_for_job(self, job_id):
            assert job_id == "job_cleaning"
            return "project-1"

    handler = LowRiskCleaningProcessingHandler(
        Projects(),
        lambda job, project_id: "dataset-1" if job.workspace_id == "workspace" and project_id == "project-1" else None,
        lambda *args: calls.append(args),
    )
    job = type("Job", (), {"id": "job_cleaning", "workspace_id": "workspace"})()

    handler(job)

    assert calls == [("workspace", "project-1", "dataset-1", job)]


def test_persistent_low_risk_cleaning_dispatches_to_redis_without_api_background_task(monkeypatch):
    queued = []
    monkeypatch.setattr(main, "PERSISTENT_IMPORT_WORKFLOW", object())
    monkeypatch.setattr(main, "RedisJobQueue", lambda _url: type("Queue", (), {"enqueue": lambda self, job_id: queued.append(job_id)})())
    background_tasks = BackgroundTasks()
    workflows = main.WorkflowRepository()
    job = workflows.create_job("workspace", ["dataset-1"], current_step="cleaning-planning")

    main.dispatch_low_risk_cleaning_plan_job(background_tasks, "workspace", "project-1", "dataset-1", workflows, job)

    assert queued == [job.id]
    assert background_tasks.tasks == []


def test_cleaning_plan_requires_approval_for_low_confidence_and_pii():
    dataset = parse_csv("input.csv", b"email,tarih,tutar,aciklama\na@b.com,01.08.2026,120,not\n", "ws")
    assess_quality(dataset)
    plan = build_cleaning_plan(dataset)
    assert plan["state"] == "READY_FOR_REVIEW"
    assert any(step["action"] == "protect_pii" and step["approval_required"] for step in plan["steps"])
    assert any(step["action"] == "normalize_date" and not step["approval_required"] for step in plan["steps"])


def test_cleaning_plan_review_stays_in_its_project():
    client = TestClient(app); workspace_id = str(uuid4())
    company = client.post(f"/api/workspaces/{workspace_id}/companies", json={"name": "Test"}).json()
    project = client.post(f"/api/workspaces/{workspace_id}/companies/{company['id']}/projects", json={"name": "Plan"}).json()
    imported = client.post(f"/api/imports?workspace_id={workspace_id}&project_id={project['id']}", files={"file": ("p.csv", b"email,tarih\na@b.com,01.08.2026\n", "text/csv")}).json()["dataset"]
    response = client.post(f"/api/workspaces/{workspace_id}/projects/{project['id']}/datasets/{imported['id']}/cleaning-plan/review")
    assert response.status_code == 201
    reviews = client.get(f"/api/workspaces/{workspace_id}/projects/{project['id']}/reviews").json()["items"]
    assert reviews[0]["subject_ref"] == f"{imported['id']}:cleaning-plan"


def test_cleaning_plan_review_uses_submitted_plan_without_rebuilding():
    client = TestClient(app); workspace_id = str(uuid4())
    company = client.post(f"/api/workspaces/{workspace_id}/companies", json={"name": "Test"}).json()
    project = client.post(f"/api/workspaces/{workspace_id}/companies/{company['id']}/projects", json={"name": "Plan"}).json()
    imported = client.post(f"/api/imports?workspace_id={workspace_id}&project_id={project['id']}", files={"file": ("p.csv", b"email,tarih\na@b.com,01.08.2026\n", "text/csv")}).json()["dataset"]
    plan = {"state": "READY_FOR_REVIEW", "steps": [{"field": "email", "action": "protect_pii", "risk": "HIGH", "approval_required": True, "reason": "Ekranda görülen plan incelemeye gider."}]}

    response = client.post(f"/api/workspaces/{workspace_id}/projects/{project['id']}/datasets/{imported['id']}/cleaning-plan/review", json={"plan": plan})

    assert response.status_code == 201
    reviews = client.get(f"/api/workspaces/{workspace_id}/projects/{project['id']}/reviews").json()["items"]
    assert reviews[0]["detail"]["plan"] == plan


def test_cleaning_plan_runs_as_background_job():
    client = TestClient(app); workspace_id = str(uuid4())
    company = client.post(f"/api/workspaces/{workspace_id}/companies", json={"name": "Temizlik"}).json()
    project = client.post(f"/api/workspaces/{workspace_id}/companies/{company['id']}/projects", json={"name": "Plan"}).json()
    imported = client.post(f"/api/imports?workspace_id={workspace_id}&project_id={project['id']}", files={"file": ("p.csv", b"email,tarih\na@b.com,01.08.2026\n", "text/csv")}).json()["dataset"]

    response = client.post(f"/api/workspaces/{workspace_id}/projects/{project['id']}/datasets/{imported['id']}/cleaning-plan/jobs")
    payload = client.get(f"/api/workspaces/{workspace_id}/projects/{project['id']}/datasets/{imported['id']}/cleaning-plan/jobs/{response.json()['id']}").json()

    assert response.status_code == 202
    assert response.json()["current_step"] == "cleaning-plan-planning"
    assert payload["state"] == "COMPLETED"
    assert payload["current_step"] == "cleaning-plan-complete"
    assert payload["result"]["state"] == "READY_FOR_REVIEW"


def test_failed_cleaning_plan_can_retry_from_scoped_input(monkeypatch):
    if main.PERSISTENT_COMPANY_PROJECTS is not None:
        pytest.skip("In-memory workflow contract test")
    storage = InMemoryObjectStorage()
    monkeypatch.setattr(main, "OBJECT_STORAGE", storage)
    client = TestClient(app)
    workspace_id = str(uuid4())
    company = client.post(f"/api/workspaces/{workspace_id}/companies", json={"name": "Temizleme tekrar şirketi"}).json()
    project = client.post(f"/api/workspaces/{workspace_id}/companies/{company['id']}/projects", json={"name": "Ekim"}).json()
    dataset = client.post(
        f"/api/imports?workspace_id={workspace_id}&project_id={project['id']}",
        files={"file": ("sales.csv", b"email,tarih,gelir\na@example.com,01.10.2026,120\n", "text/csv")},
    ).json()["dataset"]
    original_save = main.save_cleaning_plan_result
    monkeypatch.setattr(main, "save_cleaning_plan_result", lambda *_: (_ for _ in ()).throw(ConnectionError("temporary")))

    started = client.post(f"/api/workspaces/{workspace_id}/projects/{project['id']}/datasets/{dataset['id']}/cleaning-plan/jobs")
    job_id = started.json()["id"]
    envelope = json.loads(storage.get(job_input_ref(workspace_id, job_id)))
    failed = client.get(f"/api/workspaces/{workspace_id}/projects/{project['id']}/datasets/{dataset['id']}/cleaning-plan/jobs/{job_id}")
    monkeypatch.setattr(main, "save_cleaning_plan_result", original_save)
    retried = client.post(f"/api/workspaces/{workspace_id}/projects/{project['id']}/jobs/{job_id}/retry")
    completed = client.get(f"/api/workspaces/{workspace_id}/projects/{project['id']}/datasets/{dataset['id']}/cleaning-plan/jobs/{job_id}")

    assert started.status_code == 202
    assert envelope["payload"] == {"dataset_id": dataset["id"]}
    assert failed.json()["state"] == "FAILED"
    assert failed.json()["retryable"] is True
    assert retried.status_code == 202
    assert retried.json()["id"] == job_id
    assert retried.json()["retry_count"] == 1
    assert completed.json()["state"] == "COMPLETED"
    assert completed.json()["result"]["state"] == "READY_FOR_REVIEW"
    assert completed.json()["retryable"] is False


def test_cleaning_plan_retry_rejects_tampered_dataset_scope(monkeypatch):
    if main.PERSISTENT_COMPANY_PROJECTS is not None:
        pytest.skip("In-memory workflow contract test")
    storage = InMemoryObjectStorage()
    monkeypatch.setattr(main, "OBJECT_STORAGE", storage)
    client = TestClient(app)
    workspace_id = str(uuid4())
    company = client.post(f"/api/workspaces/{workspace_id}/companies", json={"name": "Temizleme kapsam şirketi"}).json()
    project = client.post(f"/api/workspaces/{workspace_id}/companies/{company['id']}/projects", json={"name": "Ekim"}).json()
    dataset = client.post(
        f"/api/imports?workspace_id={workspace_id}&project_id={project['id']}",
        files={"file": ("sales.csv", b"email,tarih\na@example.com,01.10.2026\n", "text/csv")},
    ).json()["dataset"]
    other_dataset = client.post(
        f"/api/imports?workspace_id={workspace_id}&project_id={project['id']}",
        files={"file": ("costs.csv", b"tarih,maliyet\n01.10.2026,80\n", "text/csv")},
    ).json()["dataset"]
    monkeypatch.setattr(main, "save_cleaning_plan_result", lambda *_: (_ for _ in ()).throw(ConnectionError("temporary")))

    started = client.post(f"/api/workspaces/{workspace_id}/projects/{project['id']}/datasets/{dataset['id']}/cleaning-plan/jobs")
    job_id = started.json()["id"]
    ref = job_input_ref(workspace_id, job_id)
    envelope = json.loads(storage.get(ref))
    envelope["payload"]["dataset_id"] = other_dataset["id"]
    storage.put(ref, json.dumps(envelope).encode("utf-8"))

    retried = client.post(f"/api/workspaces/{workspace_id}/projects/{project['id']}/jobs/{job_id}/retry")
    wrong_dataset = client.get(f"/api/workspaces/{workspace_id}/projects/{project['id']}/datasets/{other_dataset['id']}/cleaning-plan/jobs/{job_id}")
    original_dataset = client.get(f"/api/workspaces/{workspace_id}/projects/{project['id']}/datasets/{dataset['id']}/cleaning-plan/jobs/{job_id}")

    assert retried.status_code == 409
    assert wrong_dataset.status_code == 404
    assert original_dataset.status_code == 404


def test_low_risk_cleaning_apply_runs_through_durable_worker(monkeypatch):
    class FakeDatasetStore:
        def __init__(self):
            self.created = []

        def get_raw_version_for_project(self, workspace_id, project_id, dataset_id):
            return SimpleNamespace(id="raw_version_1", storage_ref="raw/source.csv")

        def find_clean_version(self, dataset_id, idempotency_key):
            return None

        def create_clean_version(self, dataset_id, parent_version_id, storage_ref, row_count, operation_id, idempotency_key=None):
            version = SimpleNamespace(id="clean_version_1", dataset_id=dataset_id, row_count=row_count)
            self.created.append((dataset_id, parent_version_id, storage_ref, row_count, operation_id, idempotency_key))
            return version

    client = TestClient(app)
    workspace_id = str(uuid4())
    company = client.post(f"/api/workspaces/{workspace_id}/companies", json={"name": "Temizlik"}).json()
    project = client.post(f"/api/workspaces/{workspace_id}/companies/{company['id']}/projects", json={"name": "Düşük risk"}).json()
    rows = "\n".join(str(120 + index) for index in range(20)).encode("utf-8")
    dataset = parse_csv("low-risk.csv", b"tutar\n" + rows + b"\n", workspace_id)
    assess_quality(dataset)
    dataset.id = "dataset_low_risk"
    dataset.project_id = project["id"]
    main.DATASETS[dataset.id] = dataset
    monkeypatch.setattr(main, "PERSISTENT_IMPORT_WORKFLOW", SimpleNamespace(_datasets=FakeDatasetStore()))
    monkeypatch.setattr(main, "OBJECT_STORAGE", InMemoryObjectStorage())
    queue = install_cleaning_worker_queue(monkeypatch)

    response = client.post(f"/api/workspaces/{workspace_id}/projects/{project['id']}/datasets/{dataset.id}/cleaning-plan/apply/jobs")
    run_cleaning_worker(queue)

    assert response.status_code == 202
    job_id = response.json()["id"]
    payload = {}
    for _ in range(10):
        job_response = client.get(f"/api/workspaces/{workspace_id}/projects/{project['id']}/datasets/{dataset.id}/cleaning-plan/apply/jobs/{job_id}")
        payload = job_response.json()
        if payload["state"] == "COMPLETED":
            break
        time.sleep(0.01)
    assert payload["state"] == "COMPLETED"
    assert payload["current_step"] == "cleaning-complete"
    assert payload["result"]["clean_version_id"] == "clean_version_1"
    assert payload["result"]["history"]["clean_row_count"] == 20


def test_failed_low_risk_cleaning_retries_without_creating_a_second_version(monkeypatch):
    if main.PERSISTENT_COMPANY_PROJECTS is not None:
        pytest.skip("In-memory workflow contract test")

    class DatasetStore:
        def __init__(self):
            self.version = None
            self.created = []

        def get_raw_version_for_project(self, workspace_id, project_id, dataset_id):
            return SimpleNamespace(id="raw_retry_1", storage_ref="raw/source.csv")

        def find_clean_version(self, dataset_id, idempotency_key):
            if self.version is not None and self.version.idempotency_key == idempotency_key:
                return self.version
            return None

        def create_clean_version(self, dataset_id, parent_version_id, storage_ref, row_count, operation_id, idempotency_key=None):
            if self.version is not None and self.version.idempotency_key == idempotency_key:
                return self.version
            self.version = SimpleNamespace(
                id="clean_retry_1",
                dataset_id=dataset_id,
                row_count=row_count,
                idempotency_key=idempotency_key,
                storage_ref=storage_ref,
            )
            self.created.append(self.version)
            return self.version

    storage = InMemoryObjectStorage()
    dataset_store = DatasetStore()
    monkeypatch.setattr(main, "PERSISTENT_IMPORT_WORKFLOW", SimpleNamespace(_datasets=dataset_store))
    monkeypatch.setattr(main, "OBJECT_STORAGE", storage)
    queue = install_cleaning_worker_queue(monkeypatch)
    client = TestClient(app)
    workspace_id = str(uuid4())
    company = client.post(f"/api/workspaces/{workspace_id}/companies", json={"name": "Temiz sürüm tekrar şirketi"}).json()
    project = client.post(f"/api/workspaces/{workspace_id}/companies/{company['id']}/projects", json={"name": "Düşük risk"}).json()
    rows = "\n".join(str(120 + index) for index in range(20)).encode("utf-8")
    dataset = parse_csv("low-risk.csv", b"tutar\n" + rows + b"\n", workspace_id)
    assess_quality(dataset)
    dataset.id = "dataset_retry_low_risk"
    dataset.project_id = project["id"]
    main.DATASETS[dataset.id] = dataset
    original_save = main.save_cleaning_result
    monkeypatch.setattr(main, "save_cleaning_result", lambda *_: (_ for _ in ()).throw(ConnectionError("temporary")))

    started = client.post(f"/api/workspaces/{workspace_id}/projects/{project['id']}/datasets/{dataset.id}/cleaning-plan/apply/jobs")
    job_id = started.json()["id"]
    assert queue.items == [job_id]
    run_cleaning_worker(queue)
    failed = client.get(f"/api/workspaces/{workspace_id}/projects/{project['id']}/datasets/{dataset.id}/cleaning-plan/apply/jobs/{job_id}")
    monkeypatch.setattr(main, "save_cleaning_result", original_save)
    retried = client.post(f"/api/workspaces/{workspace_id}/projects/{project['id']}/jobs/{job_id}/retry")
    assert queue.items == [job_id]
    run_cleaning_worker(queue)
    completed = client.get(f"/api/workspaces/{workspace_id}/projects/{project['id']}/datasets/{dataset.id}/cleaning-plan/apply/jobs/{job_id}")

    assert started.status_code == 202
    assert failed.json()["state"] == "FAILED"
    assert failed.json()["retryable"] is True
    assert len(dataset_store.created) == 1
    assert dataset_store.created[0].idempotency_key == f"{job_id}:cleaning.v2"
    assert dataset_store.created[0].storage_ref == f"clean/{workspace_id}/{dataset.id}/jobs/{job_id}/approved-cleaning.csv"
    assert retried.status_code == 202
    assert retried.json()["id"] == job_id
    assert retried.json()["retry_count"] == 1
    assert completed.json()["state"] == "COMPLETED"
    assert completed.json()["result"]["clean_version_id"] == "clean_retry_1"
    assert completed.json()["result"]["reused"] is True
    assert len(dataset_store.created) == 1
    assert completed.json()["retryable"] is False


def test_low_risk_cleaning_retry_rejects_tampered_dataset_scope(monkeypatch):
    if main.PERSISTENT_COMPANY_PROJECTS is not None:
        pytest.skip("In-memory workflow contract test")

    class DatasetStore:
        def __init__(self):
            self.version = None

        def get_raw_version_for_project(self, workspace_id, project_id, dataset_id):
            return SimpleNamespace(id="raw_scope_1", storage_ref="raw/source.csv")

        def find_clean_version(self, dataset_id, idempotency_key):
            return self.version

        def create_clean_version(self, dataset_id, parent_version_id, storage_ref, row_count, operation_id, idempotency_key=None):
            self.version = SimpleNamespace(id="clean_scope_1", dataset_id=dataset_id, row_count=row_count, idempotency_key=idempotency_key)
            return self.version

    storage = InMemoryObjectStorage()
    monkeypatch.setattr(main, "PERSISTENT_IMPORT_WORKFLOW", SimpleNamespace(_datasets=DatasetStore()))
    monkeypatch.setattr(main, "OBJECT_STORAGE", storage)
    queue = install_cleaning_worker_queue(monkeypatch)
    client = TestClient(app)
    workspace_id = str(uuid4())
    company = client.post(f"/api/workspaces/{workspace_id}/companies", json={"name": "Temiz sürüm kapsam şirketi"}).json()
    project = client.post(f"/api/workspaces/{workspace_id}/companies/{company['id']}/projects", json={"name": "Düşük risk"}).json()
    rows = "\n".join(str(120 + index) for index in range(20)).encode("utf-8")
    dataset = parse_csv("low-risk.csv", b"tutar\n" + rows + b"\n", workspace_id)
    assess_quality(dataset)
    dataset.id = "dataset_scope_low_risk"
    dataset.project_id = project["id"]
    main.DATASETS[dataset.id] = dataset
    other_dataset = parse_csv("other.csv", b"maliyet\n80\n", workspace_id)
    assess_quality(other_dataset)
    other_dataset.id = "dataset_scope_other"
    other_dataset.project_id = project["id"]
    main.DATASETS[other_dataset.id] = other_dataset
    monkeypatch.setattr(main, "save_cleaning_result", lambda *_: (_ for _ in ()).throw(ConnectionError("temporary")))

    started = client.post(f"/api/workspaces/{workspace_id}/projects/{project['id']}/datasets/{dataset.id}/cleaning-plan/apply/jobs")
    job_id = started.json()["id"]
    run_cleaning_worker(queue)
    ref = job_input_ref(workspace_id, job_id)
    envelope = json.loads(storage.get(ref))
    envelope["payload"]["dataset_id"] = other_dataset.id
    storage.put(ref, json.dumps(envelope).encode("utf-8"))

    retried = client.post(f"/api/workspaces/{workspace_id}/projects/{project['id']}/jobs/{job_id}/retry")
    wrong_dataset = client.get(f"/api/workspaces/{workspace_id}/projects/{project['id']}/datasets/{other_dataset.id}/cleaning-plan/apply/jobs/{job_id}")
    original_dataset = client.get(f"/api/workspaces/{workspace_id}/projects/{project['id']}/datasets/{dataset.id}/cleaning-plan/apply/jobs/{job_id}")

    assert retried.status_code == 409
    assert wrong_dataset.status_code == 404
    assert original_dataset.status_code == 404
