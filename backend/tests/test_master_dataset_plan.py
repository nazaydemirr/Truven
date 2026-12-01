import json
import pytest
from fastapi import BackgroundTasks
from fastapi.testclient import TestClient
from uuid import uuid4

from app import main
from app.ai.contracts import LLMCompletionResponse
from app.main import app
from app.services.data_engine import dataset_from_rows
from app.services.job_inputs import job_input_ref, save_job_input
from app.services.master_dataset_plan import MasterDatasetPlanningService, materialize_master_dataset, safe_dataset_catalog
from app.services.storage import InMemoryObjectStorage
from app.worker.job_processing import MasterDatasetPlanProcessingHandler


def test_master_dataset_plan_worker_validates_project_scoped_input_before_execution():
    calls = []

    class Projects:
        def project_id_for_job(self, job_id):
            assert job_id == "job_master_plan"
            return "project-1"

    handler = MasterDatasetPlanProcessingHandler(
        Projects(),
        lambda job, project_id: job.workspace_id == "workspace" and project_id == "project-1",
        lambda *args: calls.append(args),
    )
    job = type("Job", (), {"id": "job_master_plan", "workspace_id": "workspace"})()

    handler(job)

    assert calls == [("workspace", "project-1", job)]


def test_persistent_master_dataset_plan_dispatches_to_redis_without_api_background_task(monkeypatch):
    queued = []
    monkeypatch.setattr(main, "PERSISTENT_IMPORT_WORKFLOW", object())
    monkeypatch.setattr(main, "RedisJobQueue", lambda _url: type("Queue", (), {"enqueue": lambda self, job_id: queued.append(job_id)})())
    background_tasks = BackgroundTasks()
    workflows = main.WorkflowRepository()
    job = workflows.create_job("workspace", [], current_step="master-dataset-planning")

    main.dispatch_master_dataset_plan_job(background_tasks, "workspace", "project-1", workflows, job)

    assert queued == [job.id]
    assert background_tasks.tasks == []


def test_persistent_master_dataset_plan_retry_returns_to_redis_queue(monkeypatch):
    storage = InMemoryObjectStorage()
    workflows = main.WorkflowRepository()
    job = workflows.create_job("workspace", [], current_step="master-dataset-plan-review")
    workflows.transition(job.id, "RUNNING")
    workflows.fail(job.id, "WORKFLOW_TIMEOUT")
    save_job_input(
        storage,
        workspace_id="workspace",
        project_id="project-1",
        job_id=job.id,
        job_type="master-dataset-plan",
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


def datasets():
    sales = dataset_from_rows("Satışlar", ["sale_id", "customer_id", "gelir"], [
        {"sale_id": "s1", "customer_id": "c1", "gelir": "120"},
        {"sale_id": "s2", "customer_id": "c2", "gelir": "180"},
    ], "ws_1", b"sales")
    sales.id = "sales"
    customers = dataset_from_rows("Müşteriler", ["customer_id", "segment", "email"], [
        {"customer_id": "c1", "segment": "Yeni", "email": "a@example.com"},
        {"customer_id": "c2", "segment": "Sadık", "email": "b@example.com"},
    ], "ws_1", b"customers")
    customers.id = "customers"
    return sales, customers


def test_catalog_never_exposes_values_or_pii_fields():
    catalog = safe_dataset_catalog(list(datasets()))
    encoded = json.dumps(catalog)

    assert "a@example.com" not in encoded
    assert "email" not in encoded
    assert "120" not in encoded


def test_fallback_recommends_master_and_a_reviewable_enrichment_without_mutating_data():
    sales, customers = datasets()
    result = MasterDatasetPlanningService().plan([sales, customers], "Gelir kırılımlarını incele")

    assert result["state"] == "FALLBACK"
    assert result["master_dataset_id"] == "sales"
    assert result["enrichments"] == [{
        "dataset_id": "customers", "left_key": "customer_id", "right_key": "customer_id", "columns_to_add": ["segment"],
        "reason": "customer_id alanı üzerinden teknik eşleşme önerildi; uygulamadan önce kullanıcı onayı gerekir.",
        "connection": result["enrichments"][0]["connection"],
    }]
    assert result["enrichments"][0]["connection"]["status"] == "AUTO_APPROVED"
    assert customers.rows[0]["email"] == "a@example.com"


def test_valid_ai_plan_is_accepted_but_cannot_add_pii_fields():
    class Provider:
        def complete(self, _request):
            return LLMCompletionResponse(json.dumps({
                "master_dataset_id": "sales", "record_grain": "Her satış kaydı", "summary": "Satışları müşteri segmentiyle incelemek için öneri.",
                "enrichments": [{"dataset_id": "customers", "left_key": "customer_id", "right_key": "customer_id", "columns_to_add": ["segment"], "reason": "Segment kırılımı eklenebilir."}],
            }))

    result = MasterDatasetPlanningService(Provider()).plan(list(datasets()))

    assert result["state"] == "COMPLETED"
    assert result["enrichments"][0]["columns_to_add"] == ["segment"]


def test_ai_plan_does_not_present_a_low_coverage_join_as_ready_to_apply():
    sales, customers = datasets()
    customers.rows[1]["customer_id"] = "başka-müşteri"

    class Provider:
        def complete(self, _request):
            return LLMCompletionResponse(json.dumps({
                "master_dataset_id": "sales", "record_grain": "Her satış kaydı", "summary": "Segment ekleme önerisi.",
                "enrichments": [{"dataset_id": "customers", "left_key": "customer_id", "right_key": "customer_id", "columns_to_add": ["segment"], "reason": "Segment kırılımı eklenebilir."}],
            }))

    result = MasterDatasetPlanningService(Provider()).plan([sales, customers])

    assert result["state"] == "COMPLETED"
    assert result["enrichments"] == []
    assert "ana tabloya eklenmedi" in result["summary"]
    assert result["deferred_connections"] == [{
        "dataset_id": "customers",
        "source_name": "Müşteriler",
        "reason": "Kayıtların yalnızca %50.0 kadarı eşleşiyor. Eksik eşleşen kayıtların aynı kimlik biçimini kullanıp kullanmadığını kontrol edin.",
        "connection": result["deferred_connections"][0]["connection"],
    }]


def test_ai_plan_with_unknown_or_pii_field_falls_back():
    class Provider:
        def complete(self, _request):
            return LLMCompletionResponse(json.dumps({
                "master_dataset_id": "sales", "record_grain": "Her satış kaydı", "summary": "test",
                "enrichments": [{"dataset_id": "customers", "left_key": "customer_id", "right_key": "customer_id", "columns_to_add": ["email"], "reason": "test"}],
            }))

    result = MasterDatasetPlanningService(Provider()).plan(list(datasets()))

    assert result["state"] == "FALLBACK"
    assert result["error_code"] == "LLM_OUTPUT_REJECTED"


def test_approved_plan_creates_a_separate_master_artifact_without_source_mutation():
    sales, customers = datasets()
    plan = MasterDatasetPlanningService().plan([sales, customers])

    result = materialize_master_dataset(plan, [sales, customers])

    assert result["name"] == "Satışlar · ana veri (onaylandı)"
    assert result["columns"] == ["sale_id", "customer_id", "gelir", "segment"]
    assert result["rows"][0] == {"sale_id": "s1", "customer_id": "c1", "gelir": "120", "segment": "Yeni"}
    assert sales.rows[0] == {"sale_id": "s1", "customer_id": "c1", "gelir": "120"}
    assert result["lineage"]["enrichments"][0]["matched_row_count"] == 2


def test_materialization_rejects_a_join_that_would_multiply_master_rows():
    sales, customers = datasets()
    customers.rows.append({"customer_id": "c1", "segment": "Tekrar", "email": "copy@example.com"})
    plan = {
        "master_dataset_id": "sales", "record_grain": "Her satış kaydı", "summary": "test",
        "enrichments": [{"dataset_id": "customers", "left_key": "customer_id", "right_key": "customer_id", "columns_to_add": ["segment"], "reason": "test"}],
    }

    with pytest.raises(ValueError, match="güvenli biçimde"):
        materialize_master_dataset(plan, [sales, customers])


def test_master_plan_review_endpoint_keeps_plan_in_selected_project_only():
    from app.main import app

    client = TestClient(app)
    workspace = str(uuid4())
    company = client.post(f"/api/workspaces/{workspace}/companies", json={"name": "Plan şirketi"}).json()
    project = client.post(f"/api/workspaces/{workspace}/companies/{company['id']}/projects", json={"name": "Eylül"}).json()
    sales = client.post(f"/api/imports?workspace_id={workspace}&project_id={project['id']}", files={"file": ("sales.csv", b"sale_id,customer_id,gelir\ns1,c1,120\ns2,c2,180\n", "text/csv")}).json()["dataset"]
    customers = client.post(f"/api/imports?workspace_id={workspace}&project_id={project['id']}", files={"file": ("customers.csv", b"customer_id,segment\nc1,Yeni\nc2,Sadik\n", "text/csv")}).json()["dataset"]
    plan = {"master_dataset_id": sales["id"], "record_grain": "Her satış kaydı", "summary": "Satışlara segment ekleme önerisi.", "enrichments": [{"dataset_id": customers["id"], "left_key": "customer_id", "right_key": "customer_id", "columns_to_add": ["segment"], "reason": "Segment kırılımı eklenebilir."}]}

    response = client.post(f"/api/workspaces/{workspace}/projects/{project['id']}/master-dataset-plan/review", json={"plan": plan})

    assert response.status_code == 201
    reviews = client.get(f"/api/workspaces/{workspace}/projects/{project['id']}/reviews").json()["items"]
    assert reviews[-1]["subject_ref"] == f"{project['id']}:master-dataset-plan"


def test_master_plan_job_returns_result_for_selected_project():
    client = TestClient(app)
    workspace = str(uuid4())
    company = client.post(f"/api/workspaces/{workspace}/companies", json={"name": "Plan şirketi"}).json()
    project = client.post(f"/api/workspaces/{workspace}/companies/{company['id']}/projects", json={"name": "Eylül"}).json()
    client.post(f"/api/imports?workspace_id={workspace}&project_id={project['id']}", files={"file": ("sales.csv", b"sale_id,customer_id,gelir\ns1,c1,120\ns2,c2,180\n", "text/csv")})
    client.post(f"/api/imports?workspace_id={workspace}&project_id={project['id']}", files={"file": ("customers.csv", b"customer_id,segment\nc1,Yeni\nc2,Sadik\n", "text/csv")})

    started = client.post(f"/api/workspaces/{workspace}/projects/{project['id']}/master-dataset-plan/jobs")
    current = client.get(f"/api/workspaces/{workspace}/projects/{project['id']}/master-dataset-plan/jobs/{started.json()['id']}")

    assert started.status_code == 202
    assert started.json()["current_step"] == "master-dataset-planning"
    assert current.status_code == 200
    assert current.json()["current_step"] == "master-dataset-plan-complete"
    assert current.json()["result"]["master_dataset_id"]


def test_failed_master_dataset_plan_can_retry_from_project_scoped_input(monkeypatch):
    if main.PERSISTENT_COMPANY_PROJECTS is not None:
        pytest.skip("In-memory workflow contract test")
    storage = InMemoryObjectStorage()
    monkeypatch.setattr(main, "OBJECT_STORAGE", storage)
    client = TestClient(app)
    workspace_id = str(uuid4())
    company = client.post(f"/api/workspaces/{workspace_id}/companies", json={"name": "Ana plan tekrar şirketi"}).json()
    project = client.post(f"/api/workspaces/{workspace_id}/companies/{company['id']}/projects", json={"name": "Ekim"}).json()
    client.post(
        f"/api/imports?workspace_id={workspace_id}&project_id={project['id']}",
        files={"file": ("sales.csv", b"sale_id,customer_id,gelir\ns1,c1,120\n", "text/csv")},
    )
    original_save = main.save_master_dataset_plan_result
    monkeypatch.setattr(main, "save_master_dataset_plan_result", lambda *_: (_ for _ in ()).throw(ConnectionError("temporary")))

    started = client.post(f"/api/workspaces/{workspace_id}/projects/{project['id']}/master-dataset-plan/jobs")
    job_id = started.json()["id"]
    envelope = json.loads(storage.get(job_input_ref(workspace_id, job_id)))
    failed = client.get(f"/api/workspaces/{workspace_id}/projects/{project['id']}/master-dataset-plan/jobs/{job_id}")
    monkeypatch.setattr(main, "save_master_dataset_plan_result", original_save)
    retried = client.post(f"/api/workspaces/{workspace_id}/projects/{project['id']}/jobs/{job_id}/retry")
    completed = client.get(f"/api/workspaces/{workspace_id}/projects/{project['id']}/master-dataset-plan/jobs/{job_id}")

    assert started.status_code == 202
    assert envelope["payload"] == {}
    assert failed.json()["state"] == "FAILED"
    assert failed.json()["retryable"] is True
    assert retried.status_code == 202
    assert retried.json()["id"] == job_id
    assert retried.json()["retry_count"] == 1
    assert completed.json()["state"] == "COMPLETED"
    assert completed.json()["result"]["master_dataset_id"]
    assert completed.json()["retryable"] is False


def test_master_dataset_plan_retry_rejects_tampered_empty_payload(monkeypatch):
    if main.PERSISTENT_COMPANY_PROJECTS is not None:
        pytest.skip("In-memory workflow contract test")
    storage = InMemoryObjectStorage()
    monkeypatch.setattr(main, "OBJECT_STORAGE", storage)
    client = TestClient(app)
    workspace_id = str(uuid4())
    company = client.post(f"/api/workspaces/{workspace_id}/companies", json={"name": "Ana plan kapsam şirketi"}).json()
    project = client.post(f"/api/workspaces/{workspace_id}/companies/{company['id']}/projects", json={"name": "Ekim"}).json()
    client.post(
        f"/api/imports?workspace_id={workspace_id}&project_id={project['id']}",
        files={"file": ("sales.csv", b"sale_id,gelir\ns1,120\n", "text/csv")},
    )
    monkeypatch.setattr(main, "save_master_dataset_plan_result", lambda *_: (_ for _ in ()).throw(ConnectionError("temporary")))

    started = client.post(f"/api/workspaces/{workspace_id}/projects/{project['id']}/master-dataset-plan/jobs")
    job_id = started.json()["id"]
    ref = job_input_ref(workspace_id, job_id)
    envelope = json.loads(storage.get(ref))
    envelope["payload"] = {"unexpected": "field"}
    storage.put(ref, json.dumps(envelope).encode("utf-8"))

    retried = client.post(f"/api/workspaces/{workspace_id}/projects/{project['id']}/jobs/{job_id}/retry")
    current = client.get(f"/api/workspaces/{workspace_id}/projects/{project['id']}/master-dataset-plan/jobs/{job_id}")

    assert retried.status_code == 409
    assert current.status_code == 404
