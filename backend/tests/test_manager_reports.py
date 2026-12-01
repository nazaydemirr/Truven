import json
from uuid import uuid4

import pytest
from fastapi import BackgroundTasks
from fastapi.testclient import TestClient

from app.ai.contracts import LLMCompletionResponse
import app.main as main_module
from app.main import app
from app.services.job_inputs import job_input_ref, save_job_input
from app.services.storage import InMemoryObjectStorage
from app.services.exports import render_manager_report_pdf
from app.services.manager_reports import build_combined_manager_report_draft, build_manager_report_draft
from app.worker.job_processing import CombinedManagerReportPdfProcessingHandler, ManagerReportDraftProcessingHandler, ManagerReportPdfProcessingHandler


def test_manager_report_pdf_worker_resolves_scoped_insight_and_name_before_execution():
    calls = []

    class Projects:
        def project_id_for_job(self, job_id):
            assert job_id == "job_single_pdf"
            return "project-1"

    handler = ManagerReportPdfProcessingHandler(
        Projects(),
        lambda job, project_id: ("insight-1", "Yönetici raporu") if job.workspace_id == "workspace" and project_id == "project-1" else None,
        lambda *args: calls.append(args),
    )
    job = type("Job", (), {"id": "job_single_pdf", "workspace_id": "workspace"})()

    handler(job)

    assert calls == [("workspace", "project-1", "insight-1", "Yönetici raporu", job)]


def test_persistent_manager_report_pdf_dispatches_to_redis_without_api_background_task(monkeypatch):
    queued = []
    monkeypatch.setattr(main_module, "PERSISTENT_IMPORT_WORKFLOW", object())
    monkeypatch.setattr(main_module, "RedisJobQueue", lambda _url: type("Queue", (), {"enqueue": lambda self, job_id: queued.append(job_id)})())
    background_tasks = BackgroundTasks()
    workflows = main_module.WorkflowRepository()
    job = workflows.create_job("workspace", ["insight-1"], current_step="manager-report-planning")

    main_module.dispatch_manager_report_pdf_job(
        background_tasks, "workspace", "project-1", "insight-1", "Yönetici raporu", workflows, job
    )

    assert queued == [job.id]
    assert background_tasks.tasks == []


def test_persistent_manager_report_pdf_retry_returns_to_redis_queue(monkeypatch):
    storage = InMemoryObjectStorage()
    workflows = main_module.WorkflowRepository()
    job = workflows.create_job("workspace", ["insight-1"], current_step="manager-report-rendering")
    workflows.transition(job.id, "RUNNING")
    workflows.fail(job.id, "WORKFLOW_TIMEOUT")
    save_job_input(
        storage,
        workspace_id="workspace",
        project_id="project-1",
        job_id=job.id,
        job_type="manager-report-pdf",
        payload={"insight_id": "insight-1", "name": "Yönetici raporu"},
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
    monkeypatch.setattr(main_module, "manager_report_input_for_insight", lambda *_: ("Project", insight_result()))
    monkeypatch.setattr(main_module, "RedisJobQueue", lambda _url: type("Queue", (), {"enqueue": lambda self, job_id: queued.append(job_id)})())

    response = TestClient(app).post(
        "/api/workspaces/workspace/projects/project-1/jobs/{0}/retry".format(job.id)
    )

    assert response.status_code == 202
    assert response.json()["state"] == "QUEUED"
    assert response.json()["retry_count"] == 1
    assert queued == [job.id]


def test_combined_manager_report_pdf_worker_resolves_ordered_scope_and_name_before_execution():
    calls = []

    class Projects:
        def project_id_for_job(self, job_id):
            assert job_id == "job_combined_pdf"
            return "project-1"

    handler = CombinedManagerReportPdfProcessingHandler(
        Projects(),
        lambda job, project_id: (["insight-2", "insight-1"], "Yönetici raporu") if job.workspace_id == "workspace" and project_id == "project-1" else None,
        lambda *args: calls.append(args),
    )
    job = type("Job", (), {"id": "job_combined_pdf", "workspace_id": "workspace"})()

    handler(job)

    assert calls == [("workspace", "project-1", ["insight-2", "insight-1"], "Yönetici raporu", job)]


def test_persistent_combined_manager_report_pdf_dispatches_to_redis_without_api_background_task(monkeypatch):
    queued = []
    monkeypatch.setattr(main_module, "PERSISTENT_IMPORT_WORKFLOW", object())
    monkeypatch.setattr(main_module, "RedisJobQueue", lambda _url: type("Queue", (), {"enqueue": lambda self, job_id: queued.append(job_id)})())
    background_tasks = BackgroundTasks()
    workflows = main_module.WorkflowRepository()
    job = workflows.create_job("workspace", ["insight-1"], current_step="combined-manager-report-planning")

    main_module.dispatch_combined_manager_report_pdf_job(
        background_tasks, "workspace", "project-1", ["insight-1"], "Yönetici raporu", workflows, job
    )

    assert queued == [job.id]
    assert background_tasks.tasks == []


def test_persistent_combined_manager_report_pdf_retry_returns_to_redis_queue(monkeypatch):
    storage = InMemoryObjectStorage()
    workflows = main_module.WorkflowRepository()
    job = workflows.create_job("workspace", ["insight-2", "insight-1"], current_step="combined-manager-report-rendering")
    workflows.transition(job.id, "RUNNING")
    workflows.fail(job.id, "WORKFLOW_TIMEOUT")
    save_job_input(
        storage,
        workspace_id="workspace",
        project_id="project-1",
        job_id=job.id,
        job_type="combined-manager-report-pdf",
        payload={"insight_ids": ["insight-2", "insight-1"], "name": "Yönetici raporu"},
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
    monkeypatch.setattr(main_module, "combined_manager_report_inputs", lambda *_: ("Project", [insight_result(), insight_result()]))
    monkeypatch.setattr(main_module, "RedisJobQueue", lambda _url: type("Queue", (), {"enqueue": lambda self, job_id: queued.append(job_id)})())

    response = TestClient(app).post(
        "/api/workspaces/workspace/projects/project-1/jobs/{0}/retry".format(job.id)
    )

    assert response.status_code == 202
    assert response.json()["state"] == "QUEUED"
    assert response.json()["retry_count"] == 1
    assert queued == [job.id]


def test_manager_report_draft_worker_resolves_ordered_insight_scope_before_execution():
    calls = []

    class Projects:
        def project_id_for_job(self, job_id):
            assert job_id == "job_report_draft"
            return "project-1"

    handler = ManagerReportDraftProcessingHandler(
        Projects(),
        lambda job, project_id: ["insight-2", "insight-1"] if job.workspace_id == "workspace" and project_id == "project-1" else None,
        lambda *args: calls.append(args),
    )
    job = type("Job", (), {"id": "job_report_draft", "workspace_id": "workspace"})()

    handler(job)

    assert calls == [("workspace", "project-1", ["insight-2", "insight-1"], job)]


def test_persistent_manager_report_draft_dispatches_to_redis_without_api_background_task(monkeypatch):
    queued = []
    monkeypatch.setattr(main_module, "PERSISTENT_IMPORT_WORKFLOW", object())
    monkeypatch.setattr(main_module, "RedisJobQueue", lambda _url: type("Queue", (), {"enqueue": lambda self, job_id: queued.append(job_id)})())
    background_tasks = BackgroundTasks()
    workflows = main_module.WorkflowRepository()
    job = workflows.create_job("workspace", ["insight-1"], current_step="manager-report-draft-planning")

    main_module.dispatch_combined_manager_report_draft_job(
        background_tasks, "workspace", "project-1", ["insight-1"], workflows, job
    )

    assert queued == [job.id]
    assert background_tasks.tasks == []


def test_persistent_manager_report_draft_retry_returns_to_redis_queue(monkeypatch):
    storage = InMemoryObjectStorage()
    workflows = main_module.WorkflowRepository()
    job = workflows.create_job("workspace", ["insight-2", "insight-1"], current_step="manager-report-draft-writing")
    workflows.transition(job.id, "RUNNING")
    workflows.fail(job.id, "WORKFLOW_TIMEOUT")
    save_job_input(
        storage,
        workspace_id="workspace",
        project_id="project-1",
        job_id=job.id,
        job_type="manager-report-draft",
        payload={"insight_ids": ["insight-2", "insight-1"]},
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
    monkeypatch.setattr(main_module, "combined_manager_report_inputs", lambda *_: ("Project", [insight_result(), insight_result()]))
    monkeypatch.setattr(main_module, "RedisJobQueue", lambda _url: type("Queue", (), {"enqueue": lambda self, job_id: queued.append(job_id)})())

    response = TestClient(app).post(
        "/api/workspaces/workspace/projects/project-1/jobs/{0}/retry".format(job.id)
    )

    assert response.status_code == 202
    assert response.json()["state"] == "QUEUED"
    assert response.json()["retry_count"] == 1
    assert queued == [job.id]


def test_manager_report_draft_worker_reuses_a_saved_result_after_process_recovery(monkeypatch):
    storage = InMemoryObjectStorage()
    workflows = main_module.WorkflowRepository()
    job = workflows.create_job("workspace", ["insight-1"], current_step="manager-report-draft-writing")
    expected = {"state": "FALLBACK", "title": "Hazır rapor", "sections": []}
    monkeypatch.setattr(main_module, "OBJECT_STORAGE", storage)
    main_module.save_manager_report_draft_result("workspace", job.id, expected)
    monkeypatch.setattr(
        main_module,
        "build_combined_manager_report_draft",
        lambda *_: (_ for _ in ()).throw(AssertionError("saved draft must be reused")),
    )

    result = main_module.perform_combined_manager_report_draft_job(
        "workspace", "project-1", ["insight-1"], workflows, job
    )

    assert result == expected
    assert workflows.get(job.id).current_step == "manager-report-draft-complete"


def insight_result():
    return {
        "status": "VERIFIED",
        "title": "Kırılımlar arasında fark var",
        "summary": "gelir alanında en yüksek ortalama İzmir kırılımında 180 olarak hesaplandı.",
        "plain_language": {"what_we_saw": "İzmir öne çıktı.", "why_it_matters": "Bu fark incelenmesi gereken alanı gösterir.", "next_step": "İzmirin neden öne çıktığını kontrol edin."},
        "confidence": {"score": 80, "label": "Yüksek"},
        "evidence": {"limitations": ["Neden-sonuç kanıtlanmaz."], "trace": {"analysis_job_id": "job_1", "dataset_version": "dataset_1"}},
    }


def test_manager_report_draft_reuses_only_verified_insight_copy():
    draft = build_manager_report_draft("Eylül analizi", insight_result())

    assert draft["state"] == "FALLBACK"
    assert draft["sections"][0]["body"] == "İzmir öne çıktı."
    assert draft["limitations"] == ["Neden-sonuç kanıtlanmaz."]
    assert draft["evidence"]["analysis_job_id"] == "job_1"


def test_manager_report_draft_uses_verified_summary_when_legacy_insight_has_no_plain_language():
    legacy = insight_result() | {"plain_language": {}}

    draft = build_manager_report_draft("Eylül analizi", legacy)

    assert draft["sections"][0]["body"] == legacy["summary"]
    assert legacy["title"] in draft["sections"][1]["body"]


def test_manager_report_draft_accepts_a_bounded_ai_rephrase():
    class Provider:
        def complete(self, _request):
            return LLMCompletionResponse(json.dumps({"executive_summary": "İzmir öne çıktı; önce bu kırılımı yakından inceleyin."}))

    draft = build_manager_report_draft("Eylül analizi", insight_result(), Provider())

    assert draft["state"] == "COMPLETED"
    assert draft["executive_summary"].startswith("İzmir")


def test_combined_manager_report_uses_only_selected_verified_insights():
    second = insight_result() | {"title": "Tahmin", "plain_language": {"what_we_saw": "Ekim tahmini 120.", "why_it_matters": "Planlamaya yardımcı olur.", "next_step": "Gerçekleşeni karşılaştırın."}}
    draft = build_combined_manager_report_draft("Eylül analizi", [insight_result(), second])

    assert draft["evidence"]["insight_count"] == 2
    assert len(draft["sections"]) == 2
    assert [section["heading"] for section in draft["sections"]] == ["Kırılımlar arasında fark var", "Tahmin"]
    assert "Ne gördük?" in draft["sections"][0]["body"]
    assert "İlk adım:" in draft["sections"][0]["body"]
    assert "İzmir" in draft["executive_summary"]
    assert "Ekim" in draft["executive_summary"]


def test_combined_manager_report_supports_legacy_verified_insights_without_plain_language():
    legacy = insight_result() | {"plain_language": {}}

    draft = build_combined_manager_report_draft("Eylül analizi", [legacy])

    assert legacy["summary"] in draft["sections"][0]["body"]
    assert legacy["title"] in draft["sections"][0]["body"]


def test_combined_manager_report_requires_between_one_and_five_sources():
    with pytest.raises(ValueError, match="bir ile beş"):
        build_combined_manager_report_draft("Eylül", [])


def test_combined_manager_report_renders_each_selected_source_as_pdf_section():
    second = insight_result() | {"title": "Tahmin", "plain_language": {"what_we_saw": "Tahmin hazır.", "why_it_matters": "Planlamaya yardımcı olur.", "next_step": "Karşılaştırın."}}
    content = render_manager_report_pdf(build_combined_manager_report_draft("Eylül", [insight_result(), second]))
    assert content.startswith(b"%PDF")
    assert len(content) > 1000


def test_manager_report_draft_endpoint_is_limited_to_the_selected_project_insight():
    client = TestClient(app)
    workspace_id = str(uuid4())
    company = client.post(f"/api/workspaces/{workspace_id}/companies", json={"name": "Rapor Testi"}).json()
    project = client.post(f"/api/workspaces/{workspace_id}/companies/{company['id']}/projects", json={"name": "Eylül"}).json()
    dataset = client.post(
        f"/api/imports?workspace_id={workspace_id}&project_id={project['id']}",
        files={"file": ("sales.csv", b"tarih,gelir,bolge\n01.09.2026,100,Ankara\n02.09.2026,140,Ankara\n03.09.2026,180,Izmir\n", "text/csv")},
    ).json()["dataset"]
    analysis = client.post(f"/api/workspaces/{workspace_id}/projects/{project['id']}/datasets/{dataset['id']}/analysis/agentic").json()
    insight = client.post(f"/api/workspaces/{workspace_id}/projects/{project['id']}/analysis/{analysis['job_id']}/insights").json()

    response = client.post(f"/api/workspaces/{workspace_id}/projects/{project['id']}/insights/{insight['id']}/manager-report-draft")
    foreign = client.post(f"/api/workspaces/{workspace_id}/projects/{uuid4()}/insights/{insight['id']}/manager-report-draft")

    assert response.status_code == 200
    assert response.json()["evidence"]["analysis_job_id"] == analysis["job_id"]
    assert foreign.status_code == 404


def test_combined_manager_report_endpoint_is_project_scoped_and_rejects_duplicate_sources():
    client = TestClient(app)
    workspace_id = str(uuid4())
    company = client.post(f"/api/workspaces/{workspace_id}/companies", json={"name": "Birleşik Rapor"}).json()
    project = client.post(f"/api/workspaces/{workspace_id}/companies/{company['id']}/projects", json={"name": "Eylül"}).json()
    dataset = client.post(f"/api/imports?workspace_id={workspace_id}&project_id={project['id']}", files={"file": ("sales.csv", b"tarih,gelir\n01.09.2026,100\n02.09.2026,120\n03.09.2026,140\n", "text/csv")}).json()["dataset"]
    job = client.post(f"/api/workspaces/{workspace_id}/projects/{project['id']}/datasets/{dataset['id']}/analysis/agentic").json()["job_id"]
    insight = client.post(f"/api/workspaces/{workspace_id}/projects/{project['id']}/analysis/{job}/insights").json()

    response = client.post(f"/api/workspaces/{workspace_id}/projects/{project['id']}/manager-report-draft", json={"insight_ids": [insight["id"]]})
    duplicate = client.post(f"/api/workspaces/{workspace_id}/projects/{project['id']}/manager-report-draft", json={"insight_ids": [insight["id"], insight["id"]]})
    foreign = client.post(f"/api/workspaces/{workspace_id}/projects/{uuid4()}/manager-report-draft", json={"insight_ids": [insight["id"]]})

    assert response.status_code == 200
    assert response.json()["evidence"]["insight_count"] == 1
    assert duplicate.status_code == 422
    assert foreign.status_code == 404


def test_combined_manager_report_draft_can_run_as_background_job():
    client = TestClient(app)
    workspace_id = str(uuid4())
    company = client.post(f"/api/workspaces/{workspace_id}/companies", json={"name": "Async Rapor Taslağı"}).json()
    project = client.post(f"/api/workspaces/{workspace_id}/companies/{company['id']}/projects", json={"name": "Eylül"}).json()
    dataset = client.post(
        f"/api/imports?workspace_id={workspace_id}&project_id={project['id']}",
        files={"file": ("sales.csv", b"tarih,gelir\n01.09.2026,100\n02.09.2026,120\n03.09.2026,140\n", "text/csv")},
    ).json()["dataset"]
    analysis = client.post(f"/api/workspaces/{workspace_id}/projects/{project['id']}/datasets/{dataset['id']}/analysis/agentic").json()
    insight = client.post(f"/api/workspaces/{workspace_id}/projects/{project['id']}/analysis/{analysis['job_id']}/insights").json()

    started = client.post(
        f"/api/workspaces/{workspace_id}/projects/{project['id']}/manager-report-draft/jobs",
        json={"insight_ids": [insight["id"]]},
    )
    current = client.get(f"/api/workspaces/{workspace_id}/projects/{project['id']}/manager-report-draft/jobs/{started.json()['id']}")
    foreign = client.get(f"/api/workspaces/{workspace_id}/projects/{uuid4()}/manager-report-draft/jobs/{started.json()['id']}")

    assert started.status_code == 202
    assert started.json()["current_step"] == "manager-report-draft-planning"
    assert current.status_code == 200
    assert current.json()["state"] == "COMPLETED"
    assert current.json()["current_step"] == "manager-report-draft-complete"
    assert current.json()["result"]["evidence"]["insight_count"] == 1
    assert foreign.status_code == 404


def test_failed_manager_report_draft_can_retry_from_its_scoped_input(monkeypatch):
    if main_module.PERSISTENT_COMPANY_PROJECTS is not None:
        pytest.skip("In-memory workflow contract test")
    monkeypatch.setattr(main_module, "OBJECT_STORAGE", InMemoryObjectStorage())
    client = TestClient(app)
    workspace_id = str(uuid4())
    company = client.post(f"/api/workspaces/{workspace_id}/companies", json={"name": "Taslak tekrar şirketi"}).json()
    project = client.post(f"/api/workspaces/{workspace_id}/companies/{company['id']}/projects", json={"name": "Kasım"}).json()
    dataset = client.post(
        f"/api/imports?workspace_id={workspace_id}&project_id={project['id']}",
        files={"file": ("sales.csv", b"tarih,gelir\n01.11.2026,100\n02.11.2026,120\n03.11.2026,140\n", "text/csv")},
    ).json()["dataset"]
    analysis = client.post(f"/api/workspaces/{workspace_id}/projects/{project['id']}/datasets/{dataset['id']}/analysis/agentic").json()
    insight = client.post(f"/api/workspaces/{workspace_id}/projects/{project['id']}/analysis/{analysis['job_id']}/insights").json()
    original = main_module.build_combined_manager_report_draft
    monkeypatch.setattr(main_module, "build_combined_manager_report_draft", lambda *_: (_ for _ in ()).throw(ValueError("temporary")))

    started = client.post(
        f"/api/workspaces/{workspace_id}/projects/{project['id']}/manager-report-draft/jobs",
        json={"insight_ids": [insight["id"]]},
    )
    job_id = started.json()["id"]
    failed = client.get(f"/api/workspaces/{workspace_id}/projects/{project['id']}/manager-report-draft/jobs/{job_id}")
    monkeypatch.setattr(main_module, "build_combined_manager_report_draft", original)
    retried = client.post(f"/api/workspaces/{workspace_id}/projects/{project['id']}/jobs/{job_id}/retry")
    completed = client.get(f"/api/workspaces/{workspace_id}/projects/{project['id']}/manager-report-draft/jobs/{job_id}")

    assert started.status_code == 202
    assert failed.json()["state"] == "FAILED"
    assert failed.json()["retryable"] is True
    assert retried.status_code == 202
    assert retried.json()["id"] == job_id
    assert retried.json()["retry_count"] == 1
    assert completed.json()["state"] == "COMPLETED"
    assert completed.json()["result"]["evidence"]["insight_count"] == 1
    assert completed.json()["retryable"] is False


def test_manager_report_draft_retry_rejects_tampered_insight_references(monkeypatch):
    if main_module.PERSISTENT_COMPANY_PROJECTS is not None:
        pytest.skip("In-memory workflow contract test")
    storage = InMemoryObjectStorage()
    monkeypatch.setattr(main_module, "OBJECT_STORAGE", storage)
    client = TestClient(app)
    workspace_id = str(uuid4())
    company = client.post(f"/api/workspaces/{workspace_id}/companies", json={"name": "Taslak zarf şirketi"}).json()
    project = client.post(f"/api/workspaces/{workspace_id}/companies/{company['id']}/projects", json={"name": "Aralık"}).json()
    dataset = client.post(
        f"/api/imports?workspace_id={workspace_id}&project_id={project['id']}",
        files={"file": ("sales.csv", b"tarih,gelir\n01.12.2026,100\n02.12.2026,120\n03.12.2026,140\n", "text/csv")},
    ).json()["dataset"]
    analysis = client.post(f"/api/workspaces/{workspace_id}/projects/{project['id']}/datasets/{dataset['id']}/analysis/agentic").json()
    insight = client.post(f"/api/workspaces/{workspace_id}/projects/{project['id']}/analysis/{analysis['job_id']}/insights").json()
    monkeypatch.setattr(main_module, "build_combined_manager_report_draft", lambda *_: (_ for _ in ()).throw(ValueError("temporary")))
    started = client.post(
        f"/api/workspaces/{workspace_id}/projects/{project['id']}/manager-report-draft/jobs",
        json={"insight_ids": [insight["id"]]},
    )
    job_id = started.json()["id"]
    ref = job_input_ref(workspace_id, job_id)
    envelope = json.loads(storage.get(ref))
    envelope["payload"]["insight_ids"] = ["insight_from_another_job"]
    storage.put(ref, json.dumps(envelope).encode("utf-8"))

    response = client.post(f"/api/workspaces/{workspace_id}/projects/{project['id']}/jobs/{job_id}/retry")

    assert response.status_code == 409
    assert response.json()["detail"] == "This job cannot be retried safely"


def test_manager_report_pdf_contains_the_verified_draft_sections():
    draft = build_manager_report_draft("Eylül analizi", insight_result())

    content = render_manager_report_pdf(draft)

    assert content.startswith(b"%PDF")
    assert len(content) > 1000


def test_manager_report_pdf_export_is_scoped_to_the_selected_project(monkeypatch):
    monkeypatch.setattr("app.main.manager_report_service", lambda: None)
    client = TestClient(app)
    workspace_id = str(uuid4())
    company = client.post(f"/api/workspaces/{workspace_id}/companies", json={"name": "PDF Rapor Testi"}).json()
    project = client.post(f"/api/workspaces/{workspace_id}/companies/{company['id']}/projects", json={"name": "Eylül"}).json()
    dataset = client.post(
        f"/api/imports?workspace_id={workspace_id}&project_id={project['id']}",
        files={"file": ("sales.csv", b"tarih,gelir,bolge\n01.09.2026,100,Ankara\n02.09.2026,140,Ankara\n03.09.2026,180,Izmir\n", "text/csv")},
    ).json()["dataset"]
    analysis = client.post(f"/api/workspaces/{workspace_id}/projects/{project['id']}/datasets/{dataset['id']}/analysis/agentic").json()
    insight = client.post(f"/api/workspaces/{workspace_id}/projects/{project['id']}/analysis/{analysis['job_id']}/insights").json()

    response = client.post(f"/api/workspaces/{workspace_id}/projects/{project['id']}/insights/{insight['id']}/manager-report-pdf", json={"name": "Eylül yönetici raporu"})
    download = client.get(f"/api/workspaces/{workspace_id}/projects/{project['id']}/exports/{response.json()['id']}/download")

    assert response.status_code == 201
    assert response.json()["export_type"] == "PDF"
    assert download.content.startswith(b"%PDF")


def test_combined_manager_report_pdf_export_can_run_as_background_job(monkeypatch):
    monkeypatch.setattr("app.main.manager_report_service", lambda: None)
    client = TestClient(app)
    workspace_id = str(uuid4())
    company = client.post(f"/api/workspaces/{workspace_id}/companies", json={"name": "Async PDF Rapor"}).json()
    project = client.post(f"/api/workspaces/{workspace_id}/companies/{company['id']}/projects", json={"name": "Eylül"}).json()
    dataset = client.post(
        f"/api/imports?workspace_id={workspace_id}&project_id={project['id']}",
        files={"file": ("sales.csv", b"tarih,gelir,bolge\n01.09.2026,100,Ankara\n02.09.2026,140,Ankara\n03.09.2026,180,Izmir\n", "text/csv")},
    ).json()["dataset"]
    analysis = client.post(f"/api/workspaces/{workspace_id}/projects/{project['id']}/datasets/{dataset['id']}/analysis/agentic").json()
    insight = client.post(f"/api/workspaces/{workspace_id}/projects/{project['id']}/analysis/{analysis['job_id']}/insights").json()

    started = client.post(
        f"/api/workspaces/{workspace_id}/projects/{project['id']}/manager-report-pdf/jobs",
        json={"insight_ids": [insight["id"]], "name": "Eylül birleşik yönetici raporu"},
    )
    current = client.get(f"/api/workspaces/{workspace_id}/projects/{project['id']}/manager-report-pdf/jobs/{started.json()['id']}")

    assert started.status_code == 202
    assert started.json()["current_step"] == "combined-manager-report-planning"
    assert current.status_code == 200
    assert current.json()["state"] == "COMPLETED"
    assert current.json()["current_step"] == "combined-manager-report-complete"
    assert current.json()["result"]["export_type"] == "PDF"
    download = client.get(f"/api/workspaces/{workspace_id}/projects/{project['id']}/exports/{current.json()['result']['id']}/download")
    assert download.content.startswith(b"%PDF")


def test_failed_combined_manager_report_pdf_reuses_export_metadata_on_retry(monkeypatch):
    if main_module.PERSISTENT_COMPANY_PROJECTS is not None:
        pytest.skip("In-memory workflow contract test")
    storage = InMemoryObjectStorage()
    monkeypatch.setattr(main_module, "OBJECT_STORAGE", storage)
    monkeypatch.setattr(main_module, "manager_report_service", lambda: None)
    client = TestClient(app)
    workspace_id = str(uuid4())
    company = client.post(f"/api/workspaces/{workspace_id}/companies", json={"name": "PDF tekrar şirketi"}).json()
    project = client.post(f"/api/workspaces/{workspace_id}/companies/{company['id']}/projects", json={"name": "Kasım"}).json()
    dataset = client.post(
        f"/api/imports?workspace_id={workspace_id}&project_id={project['id']}",
        files={"file": ("sales.csv", b"tarih,gelir\n01.11.2026,100\n02.11.2026,120\n03.11.2026,140\n", "text/csv")},
    ).json()["dataset"]
    analysis = client.post(f"/api/workspaces/{workspace_id}/projects/{project['id']}/datasets/{dataset['id']}/analysis/agentic").json()
    insight = client.post(f"/api/workspaces/{workspace_id}/projects/{project['id']}/analysis/{analysis['job_id']}/insights").json()
    original_save = main_module.save_manager_report_pdf_result
    monkeypatch.setattr(main_module, "save_manager_report_pdf_result", lambda *_: (_ for _ in ()).throw(ConnectionError("temporary")))

    started = client.post(
        f"/api/workspaces/{workspace_id}/projects/{project['id']}/manager-report-pdf/jobs",
        json={"insight_ids": [insight["id"]], "name": "Kasım birleşik yönetici raporu"},
    )
    job_id = started.json()["id"]
    failed = client.get(f"/api/workspaces/{workspace_id}/projects/{project['id']}/manager-report-pdf/jobs/{job_id}")
    first_exports = main_module.export_repository().list_for_project(workspace_id, project["id"])
    monkeypatch.setattr(main_module, "save_manager_report_pdf_result", original_save)
    monkeypatch.setattr(main_module, "render_manager_report_pdf", lambda *_: (_ for _ in ()).throw(AssertionError("existing PDF must be reused")))
    retried = client.post(f"/api/workspaces/{workspace_id}/projects/{project['id']}/jobs/{job_id}/retry")
    completed = client.get(f"/api/workspaces/{workspace_id}/projects/{project['id']}/manager-report-pdf/jobs/{job_id}")
    final_exports = main_module.export_repository().list_for_project(workspace_id, project["id"])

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


def test_combined_manager_report_pdf_rejects_invalid_evidence_before_queueing():
    client = TestClient(app)
    workspace_id = str(uuid4())
    company = client.post(f"/api/workspaces/{workspace_id}/companies", json={"name": "PDF kapsam şirketi"}).json()
    project = client.post(f"/api/workspaces/{workspace_id}/companies/{company['id']}/projects", json={"name": "Aralık"}).json()

    response = client.post(
        f"/api/workspaces/{workspace_id}/projects/{project['id']}/manager-report-pdf/jobs",
        json={"insight_ids": ["missing_insight"], "name": "Aralık birleşik yönetici raporu"},
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Insight not found in selected project"


def test_failed_single_manager_report_pdf_reuses_export_metadata_on_retry(monkeypatch):
    if main_module.PERSISTENT_COMPANY_PROJECTS is not None:
        pytest.skip("In-memory workflow contract test")
    storage = InMemoryObjectStorage()
    monkeypatch.setattr(main_module, "OBJECT_STORAGE", storage)
    monkeypatch.setattr(main_module, "manager_report_service", lambda: None)
    client = TestClient(app)
    workspace_id = str(uuid4())
    company = client.post(f"/api/workspaces/{workspace_id}/companies", json={"name": "Tek PDF tekrar şirketi"}).json()
    project = client.post(f"/api/workspaces/{workspace_id}/companies/{company['id']}/projects", json={"name": "Ocak"}).json()
    dataset = client.post(
        f"/api/imports?workspace_id={workspace_id}&project_id={project['id']}",
        files={"file": ("sales.csv", b"tarih,gelir\n01.01.2027,100\n02.01.2027,120\n03.01.2027,140\n", "text/csv")},
    ).json()["dataset"]
    analysis = client.post(f"/api/workspaces/{workspace_id}/projects/{project['id']}/datasets/{dataset['id']}/analysis/agentic").json()
    insight = client.post(f"/api/workspaces/{workspace_id}/projects/{project['id']}/analysis/{analysis['job_id']}/insights").json()
    original_save = main_module.save_manager_report_pdf_result
    monkeypatch.setattr(main_module, "save_manager_report_pdf_result", lambda *_: (_ for _ in ()).throw(ConnectionError("temporary")))

    started = client.post(
        f"/api/workspaces/{workspace_id}/projects/{project['id']}/insights/{insight['id']}/manager-report-pdf/jobs",
        json={"name": "Ocak yönetici raporu"},
    )
    job_id = started.json()["id"]
    failed = client.get(f"/api/workspaces/{workspace_id}/projects/{project['id']}/insights/{insight['id']}/manager-report-pdf/jobs/{job_id}")
    wrong_insight = client.get(f"/api/workspaces/{workspace_id}/projects/{project['id']}/insights/{uuid4()}/manager-report-pdf/jobs/{job_id}")
    first_exports = main_module.export_repository().list_for_project(workspace_id, project["id"])
    monkeypatch.setattr(main_module, "save_manager_report_pdf_result", original_save)
    monkeypatch.setattr(main_module, "render_manager_report_pdf", lambda *_: (_ for _ in ()).throw(AssertionError("existing PDF must be reused")))
    retried = client.post(f"/api/workspaces/{workspace_id}/projects/{project['id']}/jobs/{job_id}/retry")
    completed = client.get(f"/api/workspaces/{workspace_id}/projects/{project['id']}/insights/{insight['id']}/manager-report-pdf/jobs/{job_id}")
    final_exports = main_module.export_repository().list_for_project(workspace_id, project["id"])

    assert started.status_code == 202
    assert failed.json()["state"] == "FAILED"
    assert failed.json()["retryable"] is True
    assert wrong_insight.status_code == 404
    assert len(first_exports) == 1
    assert retried.status_code == 202
    assert retried.json()["id"] == job_id
    assert retried.json()["retry_count"] == 1
    assert completed.json()["state"] == "COMPLETED"
    assert completed.json()["result"]["id"] == first_exports[0].id
    assert final_exports == first_exports
    assert completed.json()["retryable"] is False


def test_single_manager_report_pdf_rejects_invalid_insight_before_queueing():
    client = TestClient(app)
    workspace_id = str(uuid4())
    company = client.post(f"/api/workspaces/{workspace_id}/companies", json={"name": "Tek PDF kapsam şirketi"}).json()
    project = client.post(f"/api/workspaces/{workspace_id}/companies/{company['id']}/projects", json={"name": "Şubat"}).json()

    response = client.post(
        f"/api/workspaces/{workspace_id}/projects/{project['id']}/insights/missing_insight/manager-report-pdf/jobs",
        json={"name": "Şubat yönetici raporu"},
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Insight not found in selected project"
