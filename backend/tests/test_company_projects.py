from fastapi.testclient import TestClient
from os import getenv
from uuid import uuid4
from io import BytesIO
from openpyxl import Workbook
import pytest

import app.main as main
from app.main import app
from app.models.datasets import Dataset as PersistedDataset, DatasetVersion
from app.db import create_database_engine
from app.models.companies import PostgresCompanyProjectRepository, Project
from app.models.datasets import PostgresDatasetRepository
from app.models.datasets import DatasetRepository
from app.models.identity import PostgresWorkspaceRepository


def test_company_api_keeps_projects_scoped_to_their_company_and_workspace():
    client = TestClient(app)
    workspace_id = str(uuid4())

    company = client.post(f"/api/workspaces/{workspace_id}/companies", json={"name": "Kuzey Yıldızı"})
    project = client.post(
        f"/api/workspaces/{workspace_id}/companies/{company.json()['id']}/projects",
        json={"name": "Yaz kampanyası", "objective": "Kampanya etkisini incele"},
    )
    companies = client.get(f"/api/workspaces/{workspace_id}/companies")
    projects = client.get(f"/api/workspaces/{workspace_id}/companies/{company.json()['id']}/projects")
    foreign_workspace = client.get(f"/api/workspaces/{uuid4()}/companies/{company.json()['id']}/projects")

    assert company.status_code == 201
    assert project.status_code == 201
    assert companies.json()["items"] == [{"id": company.json()["id"], "name": "Kuzey Yıldızı", "project_count": 1}]
    assert projects.json()["items"] == [{
        "id": project.json()["id"],
        "name": "Yaz kampanyası",
        "objective": "Kampanya etkisini incele",
        "status": "ACTIVE",
        "created_at": project.json()["created_at"],
        "dataset_count": 0,
        "insight_count": 0,
        "report_count": 0,
        "review_count": 0,
        "last_activity_at": project.json()["created_at"],
        "last_activity_type": "PROJECT_CREATED",
        "workspace_status": "VERI_BEKLIYOR",
    }]
    assert project.json()["created_at"]
    assert foreign_workspace.status_code == 404


def test_project_can_be_archived_without_crossing_workspace_boundaries():
    client = TestClient(app)
    workspace_id = str(uuid4())
    company = client.post(f"/api/workspaces/{workspace_id}/companies", json={"name": "Turkcell"}).json()
    project = client.post(f"/api/workspaces/{workspace_id}/companies/{company['id']}/projects", json={"name": "Ağustos"}).json()

    archived = client.patch(f"/api/workspaces/{workspace_id}/projects/{project['id']}", json={"status": "ARCHIVED"})
    foreign = client.patch(f"/api/workspaces/{uuid4()}/projects/{project['id']}", json={"status": "ACTIVE"})

    assert archived.status_code == 200
    assert archived.json()["status"] == "ARCHIVED"
    assert foreign.status_code == 404


def test_projects_and_companies_can_be_permanently_deleted_with_workspace_scope():
    client = TestClient(app)
    workspace_id = str(uuid4())
    other_workspace = str(uuid4())
    company = client.post(f"/api/workspaces/{workspace_id}/companies", json={"name": "Silinecek şirket"}).json()
    first = client.post(f"/api/workspaces/{workspace_id}/companies/{company['id']}/projects", json={"name": "Silinecek proje"}).json()
    second = client.post(f"/api/workspaces/{workspace_id}/companies/{company['id']}/projects", json={"name": "Kalan proje"}).json()

    foreign = client.delete(f"/api/workspaces/{other_workspace}/projects/{first['id']}")
    deleted_project = client.delete(f"/api/workspaces/{workspace_id}/projects/{first['id']}")
    remaining = client.get(f"/api/workspaces/{workspace_id}/companies/{company['id']}/projects")
    deleted_company = client.delete(f"/api/workspaces/{workspace_id}/companies/{company['id']}")
    companies = client.get(f"/api/workspaces/{workspace_id}/companies")

    assert foreign.status_code == 404
    assert deleted_project.status_code == 200
    assert deleted_project.json()["id"] == first["id"]
    assert [item["id"] for item in remaining.json()["items"]] == [second["id"]]
    assert deleted_company.status_code == 200
    assert deleted_company.json()["deleted_project_count"] == 1
    assert companies.json()["items"] == []


def test_active_project_jobs_block_project_and_company_deletion_until_cancelled():
    if main.PERSISTENT_COMPANY_PROJECTS is not None:
        pytest.skip("In-memory workflow contract test")
    client = TestClient(app)
    workspace_id = str(uuid4())
    company = client.post(f"/api/workspaces/{workspace_id}/companies", json={"name": "Korunan şirket"}).json()
    project = client.post(
        f"/api/workspaces/{workspace_id}/companies/{company['id']}/projects",
        json={"name": "Çalışan proje"},
    ).json()
    job = main.REVIEW_WORKFLOWS.create_job(workspace_id, [], current_step="analysis-tools")
    main.ANALYSIS_PROJECTS[job.id] = project["id"]

    blocked_project = client.delete(f"/api/workspaces/{workspace_id}/projects/{project['id']}")
    blocked_company = client.delete(f"/api/workspaces/{workspace_id}/companies/{company['id']}")

    assert blocked_project.status_code == 409
    assert blocked_project.json()["detail"] == "Bu projede devam eden işler var. Silmeden önce işleri iptal edin veya tamamlanmasını bekleyin."
    assert blocked_company.status_code == 409
    assert blocked_company.json()["detail"] == 'Açık işi olan projeler: "Çalışan proje". Silmeden önce bu işleri iptal edin veya tamamlayın.'
    assert blocked_company.json()["code"] == "OPEN_PROJECT_JOBS"
    assert blocked_company.json()["blocking_project_count"] == 1
    assert blocked_company.json()["blocking_projects"] == [{"id": project["id"], "name": "Çalışan proje"}]

    cancelled = client.post(f"/api/workspaces/{workspace_id}/projects/{project['id']}/jobs/{job.id}/cancel")
    deleted_project = client.delete(f"/api/workspaces/{workspace_id}/projects/{project['id']}")
    deleted_company = client.delete(f"/api/workspaces/{workspace_id}/companies/{company['id']}")

    assert cancelled.status_code == 202
    assert deleted_project.status_code == 200
    assert deleted_company.status_code == 200


def test_review_waiting_and_paused_jobs_block_deletion_until_cancelled():
    if main.PERSISTENT_COMPANY_PROJECTS is not None:
        pytest.skip("In-memory workflow contract test")
    client = TestClient(app)
    workspace_id = str(uuid4())
    company = client.post(f"/api/workspaces/{workspace_id}/companies", json={"name": "Açık işler şirketi"}).json()
    waiting_project = client.post(
        f"/api/workspaces/{workspace_id}/companies/{company['id']}/projects",
        json={"name": "Karar bekleyen proje"},
    ).json()
    paused_project = client.post(
        f"/api/workspaces/{workspace_id}/companies/{company['id']}/projects",
        json={"name": "Duraklatılmış proje"},
    ).json()

    waiting_job = main.REVIEW_WORKFLOWS.create_job(workspace_id, [], current_step="analysis-tools")
    main.ANALYSIS_PROJECTS[waiting_job.id] = waiting_project["id"]
    main.REVIEW_WORKFLOWS.transition(waiting_job.id, "RUNNING")
    main.REVIEW_WORKFLOWS.transition(waiting_job.id, "WAITING_FOR_REVIEW")
    paused_job = main.REVIEW_WORKFLOWS.create_job(workspace_id, [], current_step="analysis-tools")
    main.ANALYSIS_PROJECTS[paused_job.id] = paused_project["id"]
    main.REVIEW_WORKFLOWS.transition(paused_job.id, "RUNNING")
    main.REVIEW_WORKFLOWS.transition(paused_job.id, "PAUSED")

    blocked_waiting_project = client.delete(f"/api/workspaces/{workspace_id}/projects/{waiting_project['id']}")
    blocked_company = client.delete(f"/api/workspaces/{workspace_id}/companies/{company['id']}")
    assert blocked_waiting_project.status_code == 409
    assert blocked_company.status_code == 409
    assert '"Karar bekleyen proje"' in blocked_company.json()["detail"]
    assert '"Duraklatılmış proje"' in blocked_company.json()["detail"]
    assert blocked_company.json()["blocking_project_count"] == 2
    assert {item["id"] for item in blocked_company.json()["blocking_projects"]} == {waiting_project["id"], paused_project["id"]}

    cancelled_waiting = client.post(f"/api/workspaces/{workspace_id}/projects/{waiting_project['id']}/jobs/{waiting_job.id}/cancel")
    deleted_waiting_project = client.delete(f"/api/workspaces/{workspace_id}/projects/{waiting_project['id']}")
    still_blocked_company = client.delete(f"/api/workspaces/{workspace_id}/companies/{company['id']}")
    assert cancelled_waiting.status_code == 202
    assert cancelled_waiting.json()["state"] == "CANCELLED"
    assert deleted_waiting_project.status_code == 200
    assert still_blocked_company.status_code == 409

    cancelled_paused = client.post(f"/api/workspaces/{workspace_id}/projects/{paused_project['id']}/jobs/{paused_job.id}/cancel")
    deleted_company = client.delete(f"/api/workspaces/{workspace_id}/companies/{company['id']}")
    assert cancelled_paused.status_code == 202
    assert cancelled_paused.json()["state"] == "CANCELLED"
    assert deleted_company.status_code == 200


def test_company_deletion_conflict_detail_is_bounded_and_single_line():
    projects = [
        Project(f"project-{index}", "workspace", "company", name, None)
        for index, name in enumerate([
            "  Birinci\nproje  ",
            "İkinci proje " + "çok-uzun-" * 10,
            "Üçüncü proje",
            "Mesajda gösterilmemesi gereken dördüncü proje",
        ])
    ]

    detail = main.company_deletion_conflict_detail(projects)

    assert detail.startswith('Açık işi olan projeler: "Birinci proje", "İkinci proje ')
    assert "...\"" in detail
    assert "ve 1 proje daha" in detail
    assert "dördüncü" not in detail
    assert "\n" not in detail


def test_import_rejects_a_project_from_another_workspace():
    client = TestClient(app)
    owner_workspace = str(uuid4())
    other_workspace = str(uuid4())
    company = client.post(f"/api/workspaces/{owner_workspace}/companies", json={"name": "Kuzey Yıldızı"}).json()
    project = client.post(
        f"/api/workspaces/{owner_workspace}/companies/{company['id']}/projects",
        json={"name": "Satış analizi"},
    ).json()

    response = client.post(
        f"/api/imports?workspace_id={other_workspace}&project_id={project['id']}",
        files={"file": ("sales.csv", b"campaign_id,sales\na,120\n", "text/csv")},
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Project not found"


def test_project_dataset_api_returns_only_the_selected_projects_imports():
    client = TestClient(app)
    workspace_id = str(uuid4())
    company = client.post(f"/api/workspaces/{workspace_id}/companies", json={"name": "Kuzey Yıldızı"}).json()
    first = client.post(f"/api/workspaces/{workspace_id}/companies/{company['id']}/projects", json={"name": "Satış"}).json()
    second = client.post(f"/api/workspaces/{workspace_id}/companies/{company['id']}/projects", json={"name": "Stok"}).json()
    client.post(f"/api/imports?workspace_id={workspace_id}&project_id={first['id']}", files={"file": ("sales.csv", b"id,sales\n1,10\n", "text/csv")})
    client.post(f"/api/imports?workspace_id={workspace_id}&project_id={second['id']}", files={"file": ("stock.csv", b"id,stock\n1,5\n", "text/csv")})

    response = client.get(f"/api/workspaces/{workspace_id}/projects/{first['id']}/datasets")

    assert response.status_code == 200
    assert [item["name"] for item in response.json()["items"]] == ["sales"]
    assert "raw_version_id" in response.json()["items"][0]


def test_project_import_job_processes_the_uploaded_source_in_the_background():
    client = TestClient(app)
    workspace_id = str(uuid4())
    company = client.post(f"/api/workspaces/{workspace_id}/companies", json={"name": "Kuzey Yıldızı"}).json()
    project = client.post(f"/api/workspaces/{workspace_id}/companies/{company['id']}/projects", json={"name": "Satış"}).json()

    started = client.post(
        f"/api/workspaces/{workspace_id}/projects/{project['id']}/imports/jobs",
        files={"file": ("sales.csv", b"id,sales\n1,10\n2,20\n", "text/csv")},
    )
    result = client.get(
        f"/api/workspaces/{workspace_id}/projects/{project['id']}/imports/jobs/{started.json()['id']}"
    )

    assert started.status_code == 202
    assert started.json()["current_step"] == "import-uploaded"
    assert result.status_code == 200
    assert result.json()["state"] == "COMPLETED"
    assert result.json()["current_step"] == "import-complete"
    assert result.json()["result"]["submissions"] == [{
        "state": "COMPLETED",
        "dataset_id": result.json()["result"]["submissions"][0]["dataset_id"],
        "dataset_version_id": result.json()["result"]["submissions"][0]["dataset_version_id"],
        "dataset_name": "sales",
        "row_count": 2,
    }]


def test_project_import_job_is_not_visible_from_another_project():
    client = TestClient(app)
    workspace_id = str(uuid4())
    company = client.post(f"/api/workspaces/{workspace_id}/companies", json={"name": "Kuzey Yıldızı"}).json()
    first = client.post(f"/api/workspaces/{workspace_id}/companies/{company['id']}/projects", json={"name": "Satış"}).json()
    second = client.post(f"/api/workspaces/{workspace_id}/companies/{company['id']}/projects", json={"name": "Stok"}).json()
    started = client.post(
        f"/api/workspaces/{workspace_id}/projects/{first['id']}/imports/jobs",
        files={"file": ("sales.csv", b"id,sales\n1,10\n", "text/csv")},
    ).json()

    foreign = client.get(f"/api/workspaces/{workspace_id}/projects/{second['id']}/imports/jobs/{started['id']}")

    assert foreign.status_code == 404


def test_project_job_queue_summary_does_not_count_another_projects_work():
    if main.PERSISTENT_COMPANY_PROJECTS is not None:
        pytest.skip("In-memory workflow contract test")
    client = TestClient(app)
    workspace_id = str(uuid4())
    company = client.post(f"/api/workspaces/{workspace_id}/companies", json={"name": "Kuzey Yıldızı"}).json()
    first = client.post(f"/api/workspaces/{workspace_id}/companies/{company['id']}/projects", json={"name": "Satış"}).json()
    second = client.post(f"/api/workspaces/{workspace_id}/companies/{company['id']}/projects", json={"name": "Stok"}).json()
    first_job = main.REVIEW_WORKFLOWS.create_job(workspace_id, [], current_step="analysis-tools")
    second_job = main.REVIEW_WORKFLOWS.create_job(workspace_id, [], current_step="analysis-tools")
    main.ANALYSIS_PROJECTS[first_job.id] = first["id"]
    main.ANALYSIS_PROJECTS[second_job.id] = second["id"]

    first_queue = client.get(f"/api/workspaces/{workspace_id}/projects/{first['id']}/jobs").json()["queue"]
    second_queue = client.get(f"/api/workspaces/{workspace_id}/projects/{second['id']}/jobs").json()["queue"]

    assert first_queue == {"queued_count": 1, "running_count": 0, "oldest_queued_at": first_job.created_at}
    assert second_queue == {"queued_count": 1, "running_count": 0, "oldest_queued_at": second_job.created_at}


def test_project_jobs_keep_active_work_visible_ahead_of_recent_terminal_history():
    if main.PERSISTENT_COMPANY_PROJECTS is not None:
        pytest.skip("In-memory workflow contract test")
    client = TestClient(app)
    workspace_id = str(uuid4())
    company = client.post(f"/api/workspaces/{workspace_id}/companies", json={"name": "Kuzey Yıldızı"}).json()
    project = client.post(f"/api/workspaces/{workspace_id}/companies/{company['id']}/projects", json={"name": "Satış"}).json()
    active_job = main.REVIEW_WORKFLOWS.create_job(workspace_id, [], current_step="analysis-tools")
    main.ANALYSIS_PROJECTS[active_job.id] = project["id"]
    main.REVIEW_WORKFLOWS.transition(active_job.id, "RUNNING")

    for index in range(12):
        completed = main.REVIEW_WORKFLOWS.create_job(workspace_id, [], current_step=f"completed-{index}")
        main.ANALYSIS_PROJECTS[completed.id] = project["id"]
        main.REVIEW_WORKFLOWS.transition(completed.id, "RUNNING")
        main.REVIEW_WORKFLOWS.transition(completed.id, "COMPLETED")

    payload = client.get(f"/api/workspaces/{workspace_id}/projects/{project['id']}/jobs").json()

    assert len(payload["items"]) == 12
    assert payload["items"][0]["id"] == active_job.id
    assert payload["items"][0]["state"] == "RUNNING"
    assert payload["queue"]["running_count"] == 1


def test_project_job_cancellation_is_scoped_and_stops_at_the_next_safe_transition():
    if main.PERSISTENT_COMPANY_PROJECTS is not None:
        pytest.skip("In-memory workflow contract test")
    client = TestClient(app)
    workspace_id = str(uuid4())
    company = client.post(f"/api/workspaces/{workspace_id}/companies", json={"name": "Kuzey Yıldızı"}).json()
    first = client.post(f"/api/workspaces/{workspace_id}/companies/{company['id']}/projects", json={"name": "Satış"}).json()
    second = client.post(f"/api/workspaces/{workspace_id}/companies/{company['id']}/projects", json={"name": "Stok"}).json()
    job = main.REVIEW_WORKFLOWS.create_job(workspace_id, [], current_step="analysis-tools")
    main.ANALYSIS_PROJECTS[job.id] = first["id"]
    main.REVIEW_WORKFLOWS.transition(job.id, "RUNNING")

    foreign = client.post(f"/api/workspaces/{workspace_id}/projects/{second['id']}/jobs/{job.id}/cancel")
    requested = client.post(f"/api/workspaces/{workspace_id}/projects/{first['id']}/jobs/{job.id}/cancel")
    stopped = main.REVIEW_WORKFLOWS.transition(job.id, "COMPLETED")

    assert foreign.status_code == 404
    assert requested.status_code == 202
    assert requested.json()["state"] == "RUNNING"
    assert requested.json()["cancel_requested"] is True
    assert stopped.state == "CANCELLED"


def test_project_job_cancellation_survives_queue_cleanup_failure(monkeypatch, caplog):
    workflows = main.WorkflowRepository()
    job = workflows.create_job("workspace", [], current_step="analysis-tools")

    class Projects:
        def get_project(self, workspace_id, project_id):
            return {"id": project_id}

    class PersistentProjects:
        engine = object()

    class UnavailableQueue:
        def discard(self, _job_id):
            raise ConnectionError("redis://user:secret@internal")

    monkeypatch.setattr(main, "company_project_repository", lambda: Projects())
    monkeypatch.setattr(main, "project_workflow_job", lambda workspace_id, project_id, job_id: workflows.get(job.id))
    monkeypatch.setattr(main, "PERSISTENT_COMPANY_PROJECTS", PersistentProjects())
    monkeypatch.setattr(main, "PERSISTENT_JOB_QUEUE", UnavailableQueue())
    monkeypatch.setattr(main, "PostgresWorkflowRepository", lambda _engine: workflows)

    with caplog.at_level("WARNING", logger="truven.api.imports"):
        response = TestClient(app).post(f"/api/workspaces/workspace/projects/project/jobs/{job.id}/cancel")

    assert response.status_code == 202
    assert response.json()["state"] == "CANCELLED"
    assert workflows.get(job.id).state == "CANCELLED"
    warning = next(item for item in caplog.records if item.message == "workflow_cancel_queue_cleanup_failed")
    assert warning.job_id == job.id
    assert warning.error_type == "ConnectionError"
    assert "redis://user:secret@internal" not in caplog.text


def test_project_job_retry_rejects_work_without_durable_inputs():
    if main.PERSISTENT_COMPANY_PROJECTS is not None:
        pytest.skip("In-memory workflow contract test")
    client = TestClient(app)
    workspace_id = str(uuid4())
    company = client.post(f"/api/workspaces/{workspace_id}/companies", json={"name": "Kuzey Yıldızı"}).json()
    project = client.post(f"/api/workspaces/{workspace_id}/companies/{company['id']}/projects", json={"name": "Satış"}).json()
    job = main.REVIEW_WORKFLOWS.create_job(workspace_id, ["dsv_1"], current_step="ask-ai-answering")
    main.ANALYSIS_PROJECTS[job.id] = project["id"]
    main.REVIEW_WORKFLOWS.transition(job.id, "RUNNING")
    main.REVIEW_WORKFLOWS.fail(job.id, "WORKFLOW_TIMEOUT")

    response = client.post(f"/api/workspaces/{workspace_id}/projects/{project['id']}/jobs/{job.id}/retry")

    assert response.status_code == 409
    assert response.json()["detail"] == "This job cannot be retried safely"


def test_project_job_retry_endpoint_requeues_a_durable_import(monkeypatch):
    workflows = main.WorkflowRepository()
    job = workflows.create_job("workspace", ["dsv_1"], current_step="import")
    workflows.transition(job.id, "RUNNING")
    job = workflows.fail(job.id, "CSV_PARSE_ERROR")

    class Projects:
        def get_project(self, workspace_id, project_id):
            return {"id": project_id}

    class Queue:
        def __init__(self):
            self.items = []

        def enqueue(self, job_id):
            self.items.append(job_id)

    queue = Queue()
    monkeypatch.setattr(main, "company_project_repository", lambda: Projects())
    monkeypatch.setattr(main, "project_workflow_jobs", lambda workspace_id, project_id: [workflows.get(job.id)])
    monkeypatch.setattr(main, "PERSISTENT_IMPORT_WORKFLOW", type("ImportWorkflow", (), {"_workflows": workflows})())
    monkeypatch.setattr(main, "RedisJobQueue", lambda redis_url: queue)

    response = TestClient(app).post(f"/api/workspaces/workspace/projects/project/jobs/{job.id}/retry")

    assert response.status_code == 202
    assert response.json()["id"] == job.id
    assert response.json()["state"] == "QUEUED"
    assert response.json()["retry_count"] == 1
    assert queue.items == [job.id]


def test_insight_overview_is_scoped_to_persisted_project_sources_not_static_values():
    client = TestClient(app)
    workspace_id = str(uuid4())
    company = client.post(f"/api/workspaces/{workspace_id}/companies", json={"name": "Kuzey Yıldızı"}).json()
    populated = client.post(f"/api/workspaces/{workspace_id}/companies/{company['id']}/projects", json={"name": "Yorumlar"}).json()
    empty = client.post(f"/api/workspaces/{workspace_id}/companies/{company['id']}/projects", json={"name": "Boş proje"}).json()
    client.post(
        f"/api/imports?workspace_id={workspace_id}&project_id={populated['id']}",
        files={"file": ("yorumlar.csv", b"yorum,puan\nharika,5\n", "text/csv")},
    )

    populated_overview = client.get(f"/api/workspaces/{workspace_id}/projects/{populated['id']}/insights/overview")
    empty_overview = client.get(f"/api/workspaces/{workspace_id}/projects/{empty['id']}/insights/overview")

    assert populated_overview.status_code == 200
    assert populated_overview.json()["summary"]["source_count"] == 1
    assert populated_overview.json()["summary"]["verified_insight_count"] == 0
    assert populated_overview.json()["items"] == []
    assert empty_overview.status_code == 200
    assert empty_overview.json()["summary"] == {
        "source_count": 0,
        "structured_source_count": 0,
        "structured_record_count": 0,
        "verified_insight_count": 0,
    }
    assert empty_overview.json()["items"] == []


def test_insight_workspace_groups_equal_qualitative_findings_and_marks_small_samples_for_review():
    def record(source_name: str, insight_id: str):
        result = {
            "title": "Yorumlarda tekrar eden bir konu var",
            "summary": "Okunabilen 1 metinde “arda” ifadesi 1 kayıtta geçti (yaklaşık %100,0).",
            "confidence": {"score": 56, "label": "Orta"},
            "evidence": {"summary": {"kind": "agentic_tool_result", "sample": 1, "text_count": 1, "theme_count": 1}, "limitations": [], "trace": {"tool": "qualitative.review.v1"}},
        }
        return {"id": insight_id, "result": result, "evidence": result["evidence"], "source": {"name": source_name, "type": "IMAGE", "kind": "IMAGE"}}

    merged = main.aggregate_insight_workspace_group([record("yorum-1.png", "ins-1"), record("yorum-2.png", "ins-2")])

    assert merged["source"]["count"] == 2
    assert merged["source"]["names"] == ["yorum-1.png", "yorum-2.png"]
    assert merged["result"]["title"] == "“arda” ifadesi 2 kaynakta tekrarlandı"
    assert merged["result"]["confidence"]["label"] == "İnceleme gerekli"
    assert merged["result"]["confidence"]["score"] == 49
    assert merged["evidence"]["trace"]["source_count"] == 2


def test_xlsx_import_creates_one_project_dataset_per_non_empty_worksheet():
    client = TestClient(app)
    workspace_id = str(uuid4())
    company = client.post(f"/api/workspaces/{workspace_id}/companies", json={"name": "Turkcell"}).json()
    project = client.post(f"/api/workspaces/{workspace_id}/companies/{company['id']}/projects", json={"name": "Ağustos"}).json()
    workbook = Workbook()
    workbook.active.title = "Satışlar"
    workbook.active.append(["day", "sales"])
    workbook.active.append([1, 120])
    campaigns = workbook.create_sheet("Kampanyalar")
    campaigns.append(["campaign", "spend"])
    campaigns.append(["Yaz", 45])
    content = BytesIO()
    workbook.save(content)

    response = client.post(f"/api/imports?workspace_id={workspace_id}&project_id={project['id']}", files={"file": ("agustos.xlsx", content.getvalue(), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")})

    assert response.status_code == 200
    assert [item["name"] for item in response.json()["datasets"]] == ["agustos · Satışlar", "agustos · Kampanyalar"]
    listed = client.get(f"/api/workspaces/{workspace_id}/projects/{project['id']}/datasets").json()["items"]
    assert {item["name"] for item in listed} == {"agustos · Satışlar", "agustos · Kampanyalar"}


def test_project_dataset_preview_returns_only_real_rows_for_selected_project():
    client = TestClient(app)
    workspace_id = str(uuid4())
    company = client.post(f"/api/workspaces/{workspace_id}/companies", json={"name": "Turkcell"}).json()
    project = client.post(f"/api/workspaces/{workspace_id}/companies/{company['id']}/projects", json={"name": "Ağustos"}).json()
    imported = client.post(f"/api/imports?workspace_id={workspace_id}&project_id={project['id']}", files={"file": ("sales.csv", b"day,sales\n1,10\n2,20\n", "text/csv")}).json()

    preview = client.get(f"/api/workspaces/{workspace_id}/projects/{project['id']}/datasets/{imported['dataset']['id']}/preview")

    assert preview.status_code == 200
    assert preview.json()["columns"] == ["day", "sales"]
    assert preview.json()["rows"] == [{"day": "1", "sales": "10"}, {"day": "2", "sales": "20"}]


def test_project_dataset_preview_reads_the_persisted_raw_version_when_memory_is_empty(monkeypatch):
    from app import main
    from app.models.datasets import Dataset, DatasetVersion

    class StoredDatasets:
        def list_for_project(self, workspace_id, project_id):
            return [Dataset("dataset-1", workspace_id, "sales.csv", "2099-08-19T10:00:00+00:00", project_id)]

        def get_raw_version_for_project(self, workspace_id, project_id, dataset_id):
            return DatasetVersion("version-1", dataset_id, "storage://sales.csv", 2, None, None, None, "2026-08-19T10:00:00+00:00")

    class StoredObjects:
        def get(self, storage_ref):
            assert storage_ref == "storage://sales.csv"
            return b"day,sales\n1,10\n2,20\n"

    monkeypatch.setattr(main, "PERSISTENT_IMPORT_WORKFLOW", type("Workflow", (), {"_datasets": StoredDatasets()})())
    monkeypatch.setattr(main, "OBJECT_STORAGE", StoredObjects())
    client = TestClient(app)
    workspace_id = str(uuid4())
    company = client.post(f"/api/workspaces/{workspace_id}/companies", json={"name": "Turkcell"}).json()
    project = client.post(f"/api/workspaces/{workspace_id}/companies/{company['id']}/projects", json={"name": "Ağustos"}).json()

    preview = client.get(f"/api/workspaces/{workspace_id}/projects/{project['id']}/datasets/dataset-1/preview")

    assert preview.status_code == 200
    assert preview.json()["columns"] == ["day", "sales"]
    assert preview.json()["rows"] == [{"day": "1", "sales": "10"}, {"day": "2", "sales": "20"}]
    assert preview.json()["row_count"] == 2


def test_project_dataset_list_exposes_the_persisted_raw_version_identifier(monkeypatch):
    from app import main
    from app.models.datasets import Dataset, DatasetVersion

    class StoredDatasets:
        def list_for_project(self, workspace_id, project_id):
            return [Dataset("dataset-1", workspace_id, "sales.csv", "2099-08-19T10:00:00+00:00", project_id)]

        def get_raw_version_for_project(self, workspace_id, project_id, dataset_id):
            return DatasetVersion("version-1", dataset_id, "storage://sales.csv", 2, None, None, None, "2026-08-19T10:00:00+00:00")

    monkeypatch.setattr(main, "PERSISTENT_IMPORT_WORKFLOW", type("Workflow", (), {"_datasets": StoredDatasets()})())
    client = TestClient(app)
    workspace_id = str(uuid4())
    company = client.post(f"/api/workspaces/{workspace_id}/companies", json={"name": "Turkcell"}).json()
    project = client.post(f"/api/workspaces/{workspace_id}/companies/{company['id']}/projects", json={"name": "Ağustos"}).json()

    response = client.get(f"/api/workspaces/{workspace_id}/projects/{project['id']}/datasets")

    assert response.status_code == 200
    assert response.json()["items"] == [{"id": "dataset-1", "name": "sales.csv", "raw_version_id": "version-1", "import_state": None, "error_code": None}]


def test_project_list_summary_uses_real_project_dataset_counts_and_status():
    client = TestClient(app)
    workspace_id = str(uuid4())
    company = client.post(f"/api/workspaces/{workspace_id}/companies", json={"name": "Turkcell"}).json()
    project = client.post(f"/api/workspaces/{workspace_id}/companies/{company['id']}/projects", json={"name": "Eylül"}).json()
    client.post(f"/api/imports?workspace_id={workspace_id}&project_id={project['id']}", files={"file": ("sales.csv", b"day,sales\n1,10\n2,20\n", "text/csv")})

    summary = client.get(f"/api/workspaces/{workspace_id}/companies/{company['id']}/projects").json()["items"][0]

    assert summary["dataset_count"] == 1
    assert summary["insight_count"] == 0
    assert summary["review_count"] == 0
    assert summary["workspace_status"] == "ANALIZE_HAZIR"


def test_project_list_summary_reads_dataset_counts_from_the_persistent_project_repository(monkeypatch):
    from app import main
    from app.models.datasets import Dataset

    class StoredDatasets:
        def list_for_project(self, workspace_id, project_id):
            return [Dataset("dataset-1", workspace_id, "sales.csv", "2099-08-19T10:00:00+00:00", project_id)]

    monkeypatch.setattr(main, "PERSISTENT_IMPORT_WORKFLOW", type("Workflow", (), {"_datasets": StoredDatasets()})())
    client = TestClient(app)
    workspace_id = str(uuid4())
    company = client.post(f"/api/workspaces/{workspace_id}/companies", json={"name": "Turkcell"}).json()
    client.post(f"/api/workspaces/{workspace_id}/companies/{company['id']}/projects", json={"name": "Eylül"})

    summary = client.get(f"/api/workspaces/{workspace_id}/companies/{company['id']}/projects").json()["items"][0]

    assert summary["dataset_count"] == 1
    assert summary["last_activity_type"] == "DATASET_IMPORTED"
    assert summary["workspace_status"] == "ANALIZE_HAZIR"


def test_dataset_repository_lists_only_the_selected_projects_datasets():
    datasets = DatasetRepository()
    first = datasets.create_dataset("ws_1", "sales.csv", project_id="prj_sales")
    datasets.create_dataset("ws_1", "inventory.csv", project_id="prj_inventory")

    assert datasets.list_for_project("ws_1", "prj_sales") == [first]


def test_project_review_api_returns_only_pending_reviews_for_that_project():
    client = TestClient(app)
    workspace_id = str(uuid4())
    company = client.post(f"/api/workspaces/{workspace_id}/companies", json={"name": "DöngürÇingin"}).json()
    first_project = client.post(f"/api/workspaces/{workspace_id}/companies/{company['id']}/projects", json={"name": "Stok"}).json()
    second_project = client.post(f"/api/workspaces/{workspace_id}/companies/{company['id']}/projects", json={"name": "Satış"}).json()
    first_review = client.post("/api/reviews", json={"workspace_id": workspace_id, "project_id": first_project["id"], "subject_ref": "dsv_stock:amount"}).json()
    client.post("/api/reviews", json={"workspace_id": workspace_id, "project_id": second_project["id"], "subject_ref": "dsv_sales:amount"})

    response = client.get(f"/api/workspaces/{workspace_id}/projects/{first_project['id']}/reviews")

    assert response.status_code == 200
    assert response.json()["items"] == [{"id": first_review["id"], "subject_ref": "dsv_stock:amount", "state": "PENDING", "detail": {}}]


def test_connection_rejects_a_dataset_outside_the_selected_project():
    client = TestClient(app)
    workspace_id = str(uuid4())
    company = client.post(f"/api/workspaces/{workspace_id}/companies", json={"name": "DöngürÇingin"}).json()
    first_project = client.post(f"/api/workspaces/{workspace_id}/companies/{company['id']}/projects", json={"name": "Stok"}).json()
    second_project = client.post(f"/api/workspaces/{workspace_id}/companies/{company['id']}/projects", json={"name": "Satış"}).json()
    stock = client.post(f"/api/imports?workspace_id={workspace_id}&project_id={first_project['id']}", files={"file": ("stock.csv", b"id,value\n1,5\n", "text/csv")}).json()
    sales = client.post(f"/api/imports?workspace_id={workspace_id}&project_id={second_project['id']}", files={"file": ("sales.csv", b"id,value\n1,10\n", "text/csv")}).json()

    response = client.post("/api/connections", json={"left_dataset_id": stock["dataset"]["id"], "right_dataset_id": sales["dataset"]["id"], "project_id": first_project["id"]})

    assert response.status_code == 404
    assert response.json()["detail"] == "Dataset not found in selected project"


def test_project_connection_api_persists_and_lists_the_technical_evidence():
    client = TestClient(app)
    workspace_id = str(uuid4())
    company = client.post(f"/api/workspaces/{workspace_id}/companies", json={"name": "DöngürÇingin"}).json()
    project = client.post(f"/api/workspaces/{workspace_id}/companies/{company['id']}/projects", json={"name": "Kampanya"}).json()
    left = client.post(
        f"/api/imports?workspace_id={workspace_id}&project_id={project['id']}",
        files={"file": ("sales.csv", b"campaign_id,sales\na,10\nb,20\n", "text/csv")},
    ).json()
    right = client.post(
        f"/api/imports?workspace_id={workspace_id}&project_id={project['id']}",
        files={"file": ("marketing.csv", b"campaign_id,spend\na,5\nb,8\n", "text/csv")},
    ).json()

    created = client.post(
        f"/api/workspaces/{workspace_id}/projects/{project['id']}/connections",
        json={"left_dataset_id": left["dataset"]["id"], "right_dataset_id": right["dataset"]["id"]},
    )
    listed = client.get(f"/api/workspaces/{workspace_id}/projects/{project['id']}/connections")

    assert created.status_code == 201
    assert created.json()["result"]["status"] == "AUTO_APPROVED"
    assert created.json()["result"]["key"] == "campaign_id"
    assert listed.status_code == 200
    assert listed.json()["items"] == [created.json()]


def test_project_connection_list_does_not_expose_another_projects_evidence():
    client = TestClient(app)
    workspace_id = str(uuid4())
    company = client.post(f"/api/workspaces/{workspace_id}/companies", json={"name": "DöngürÇingin"}).json()
    first = client.post(f"/api/workspaces/{workspace_id}/companies/{company['id']}/projects", json={"name": "Birinci"}).json()
    second = client.post(f"/api/workspaces/{workspace_id}/companies/{company['id']}/projects", json={"name": "İkinci"}).json()
    left = client.post(
        f"/api/imports?workspace_id={workspace_id}&project_id={first['id']}",
        files={"file": ("left.csv", b"id,value\n1,10\n", "text/csv")},
    ).json()
    right = client.post(
        f"/api/imports?workspace_id={workspace_id}&project_id={first['id']}",
        files={"file": ("right.csv", b"id,value\n1,20\n", "text/csv")},
    ).json()
    client.post(
        f"/api/workspaces/{workspace_id}/projects/{first['id']}/connections",
        json={"left_dataset_id": left["dataset"]["id"], "right_dataset_id": right["dataset"]["id"]},
    )

    response = client.get(f"/api/workspaces/{workspace_id}/projects/{second['id']}/connections")

    assert response.status_code == 200
    assert response.json() == {"items": []}


def test_project_connection_requiring_review_creates_a_project_review_item():
    client = TestClient(app)
    workspace_id = str(uuid4())
    company = client.post(f"/api/workspaces/{workspace_id}/companies", json={"name": "DöngürÇingin"}).json()
    project = client.post(f"/api/workspaces/{workspace_id}/companies/{company['id']}/projects", json={"name": "Kampanya"}).json()
    left = client.post(f"/api/imports?workspace_id={workspace_id}&project_id={project['id']}", files={"file": ("left.csv", b"campaign_id\na\nb\n", "text/csv")}).json()
    right = client.post(f"/api/imports?workspace_id={workspace_id}&project_id={project['id']}", files={"file": ("right.csv", b"campaign_id\na\nx\n", "text/csv")}).json()

    created = client.post(f"/api/workspaces/{workspace_id}/projects/{project['id']}/connections", json={"left_dataset_id": left["dataset"]["id"], "right_dataset_id": right["dataset"]["id"]})
    reviews = client.get(f"/api/workspaces/{workspace_id}/projects/{project['id']}/reviews")

    assert created.status_code == 201
    assert created.json()["result"]["status"] == "REVIEW_REQUIRED"
    assert created.json()["review_id"] == reviews.json()["items"][0]["id"]
    assert reviews.json()["items"][0]["subject_ref"] == f"{created.json()['id']}:connection"


def test_project_analysis_api_runs_deterministic_tools_and_returns_storage_references():
    client = TestClient(app)
    workspace_id = str(uuid4())
    company = client.post(f"/api/workspaces/{workspace_id}/companies", json={"name": "DöngürÇingin"}).json()
    project = client.post(f"/api/workspaces/{workspace_id}/companies/{company['id']}/projects", json={"name": "Satış"}).json()
    dataset = client.post(f"/api/imports?workspace_id={workspace_id}&project_id={project['id']}", files={"file": ("sales.csv", b"sales,spend,segment\n10,2,A\n12,3,A\n14,4,B\n", "text/csv")}).json()

    response = client.post(f"/api/workspaces/{workspace_id}/projects/{project['id']}/datasets/{dataset['dataset']['id']}/analysis")
    results = client.get(f"/api/workspaces/{workspace_id}/projects/{project['id']}/analysis/{response.json()['job_id']}")

    assert response.status_code == 201
    assert response.json()["state"] == "COMPLETED"
    assert [run["tool_name"] for run in response.json()["tool_runs"]] == ["trend.v1", "outliers.v1", "correlation.v1", "lag_correlation.v1", "group_mean.v1"]
    assert response.json()["tool_runs"][0]["result_ref"].startswith(f"analysis/{workspace_id}/")
    assert results.status_code == 200
    assert results.json()["items"][0]["result"] == {"direction": "UP", "change": 4.0}


def test_project_dataset_loader_rehydrates_a_persisted_source_for_analysis(monkeypatch):
    workspace_id = "workspace_1"
    project_id = "project_1"
    dataset_id = "dataset_1"

    class PersistentDatasets:
        def list_for_project(self, workspace, project):
            assert (workspace, project) == (workspace_id, project_id)
            return [PersistedDataset(dataset_id, workspace_id, "notes.csv", "2026-08-20T00:00:00+00:00", project_id)]

        def get_raw_version_for_project(self, workspace, project, dataset):
            assert (workspace, project, dataset) == (workspace_id, project_id, dataset_id)
            return DatasetVersion("version_1", dataset_id, "derived/workspace_1/notes.csv", 2, None, None, None, "2026-08-20T00:00:00+00:00")

    class Storage:
        def get(self, storage_ref):
            assert storage_ref == "derived/workspace_1/notes.csv"
            return b"topic,note\nTeslimat,Gecikme bildirildi\nDestek,Temsilci geri dondu\n"

    monkeypatch.setattr(main, "DATASETS", {})
    monkeypatch.setattr(main, "PERSISTENT_IMPORT_WORKFLOW", type("Workflow", (), {"_datasets": PersistentDatasets()})())
    monkeypatch.setattr(main, "OBJECT_STORAGE", Storage())

    dataset = main.load_project_dataset(workspace_id, project_id, dataset_id)

    assert dataset.id == dataset_id
    assert dataset.project_id == project_id
    assert dataset.columns == ["topic", "note"]
    assert len(dataset.rows) == 2


def test_project_insight_api_publishes_a_qualitative_distribution_when_no_metric_exists():
    client = TestClient(app)
    workspace_id = str(uuid4())
    company = client.post(f"/api/workspaces/{workspace_id}/companies", json={"name": "DöngürÇingin"}).json()
    project = client.post(f"/api/workspaces/{workspace_id}/companies/{company['id']}/projects", json={"name": "Müşteri notları"}).json()
    dataset = client.post(
        f"/api/imports?workspace_id={workspace_id}&project_id={project['id']}",
        files={"file": ("notes.csv", b"topic,note\nTeslimat,Gecikme bildirildi\nDestek,Temsilci geri dondu\n", "text/csv")},
    ).json()

    response = client.post(
        f"/api/workspaces/{workspace_id}/projects/{project['id']}/datasets/{dataset['dataset']['id']}/insights",
        json={},
    )

    assert response.status_code == 201
    assert response.json()["result"]["status"] == "VERIFIED"
    assert response.json()["evidence"]["summary"]["kind"] == "qualitative_distribution"
    assert response.json()["evidence"]["summary"]["sample"] == 2


def test_project_analysis_applies_exact_match_filters_and_records_them_in_each_tool_run():
    client = TestClient(app)
    workspace_id = str(uuid4())
    company = client.post(f"/api/workspaces/{workspace_id}/companies", json={"name": "DöngürÇingin"}).json()
    project = client.post(f"/api/workspaces/{workspace_id}/companies/{company['id']}/projects", json={"name": "Filtreli satış"}).json()
    dataset = client.post(
        f"/api/imports?workspace_id={workspace_id}&project_id={project['id']}",
        files={"file": ("sales.csv", b"sales,segment\n10,A\n20,A\n100,B\n", "text/csv")},
    ).json()

    response = client.post(
        f"/api/workspaces/{workspace_id}/projects/{project['id']}/datasets/{dataset['dataset']['id']}/analysis",
        json={"filters": {"segment": "A"}},
    )
    results = client.get(f"/api/workspaces/{workspace_id}/projects/{project['id']}/analysis/{response.json()['job_id']}")

    assert response.status_code == 201
    assert all(run["arguments"]["filters"] == {"segment": "A"} for run in response.json()["tool_runs"])
    assert results.json()["items"][0]["result"] == {"direction": "UP", "change": 10.0}


def test_project_analysis_records_an_approved_project_connection_as_join_audit_context():
    client = TestClient(app)
    workspace_id = str(uuid4())
    company = client.post(f"/api/workspaces/{workspace_id}/companies", json={"name": "DöngürÇingin"}).json()
    project = client.post(f"/api/workspaces/{workspace_id}/companies/{company['id']}/projects", json={"name": "Bağlantılı satış"}).json()
    left = client.post(
        f"/api/imports?workspace_id={workspace_id}&project_id={project['id']}",
        files={"file": ("sales.csv", b"customer_id,sales\n1,10\n2,20\n", "text/csv")},
    ).json()
    right = client.post(
        f"/api/imports?workspace_id={workspace_id}&project_id={project['id']}",
        files={"file": ("customers.csv", b"customer_id,segment\n1,A\n2,B\n", "text/csv")},
    ).json()
    connection = client.post(
        f"/api/workspaces/{workspace_id}/projects/{project['id']}/connections",
        json={"left_dataset_id": left["dataset"]["id"], "right_dataset_id": right["dataset"]["id"]},
    ).json()

    response = client.post(
        f"/api/workspaces/{workspace_id}/projects/{project['id']}/datasets/{left['dataset']['id']}/analysis",
        json={"connection_id": connection["id"]},
    )

    assert response.status_code == 201
    assert response.json()["tool_runs"][0]["arguments"]["join"] == {
        "connection_id": connection["id"],
        "left_dataset_id": left["dataset"]["id"],
        "right_dataset_id": right["dataset"]["id"],
        "left_key": "customer_id",
        "right_key": "customer_id",
    }


def test_project_analysis_uses_approved_join_rows_and_records_query_audit():
    client = TestClient(app)
    workspace_id = str(uuid4())
    company = client.post(f"/api/workspaces/{workspace_id}/companies", json={"name": "DöngürÇingin"}).json()
    project = client.post(f"/api/workspaces/{workspace_id}/companies/{company['id']}/projects", json={"name": "Fiziksel join"}).json()
    sales = client.post(f"/api/imports?workspace_id={workspace_id}&project_id={project['id']}", files={"file": ("sales.csv", b"customer_id,sales\n1,10\n2,20\n", "text/csv")}).json()
    customers = client.post(f"/api/imports?workspace_id={workspace_id}&project_id={project['id']}", files={"file": ("customers.csv", b"customer_id,segment\n1,A\n2,B\n", "text/csv")}).json()
    candidate = client.post(f"/api/workspaces/{workspace_id}/projects/{project['id']}/connections", json={"left_dataset_id": sales["dataset"]["id"], "right_dataset_id": customers["dataset"]["id"]}).json()

    response = client.post(f"/api/workspaces/{workspace_id}/projects/{project['id']}/datasets/{sales['dataset']['id']}/analysis", json={"connection_id": candidate["id"]})

    assert response.status_code == 201
    assert response.json()["tool_runs"][-1]["tool_name"] == "group_mean.v1"
    assert response.json()["tool_runs"][0]["arguments"]["query"]["row_count"] == 2


def test_project_analysis_results_are_not_visible_from_another_project():
    client = TestClient(app)
    workspace_id = str(uuid4())
    company = client.post(f"/api/workspaces/{workspace_id}/companies", json={"name": "DöngürÇingin"}).json()
    first = client.post(f"/api/workspaces/{workspace_id}/companies/{company['id']}/projects", json={"name": "Birinci"}).json()
    second = client.post(f"/api/workspaces/{workspace_id}/companies/{company['id']}/projects", json={"name": "İkinci"}).json()
    dataset = client.post(f"/api/imports?workspace_id={workspace_id}&project_id={first['id']}", files={"file": ("sales.csv", b"sales\n10\n12\n14\n", "text/csv")}).json()
    created = client.post(f"/api/workspaces/{workspace_id}/projects/{first['id']}/datasets/{dataset['dataset']['id']}/analysis").json()

    response = client.get(f"/api/workspaces/{workspace_id}/projects/{second['id']}/analysis/{created['job_id']}")

    assert response.status_code == 404


def test_insight_rejects_a_dataset_outside_the_selected_project():
    client = TestClient(app)
    workspace_id = str(uuid4())
    company = client.post(f"/api/workspaces/{workspace_id}/companies", json={"name": "DöngürÇingin"}).json()
    first_project = client.post(f"/api/workspaces/{workspace_id}/companies/{company['id']}/projects", json={"name": "Stok"}).json()
    second_project = client.post(f"/api/workspaces/{workspace_id}/companies/{company['id']}/projects", json={"name": "Satış"}).json()
    sales = client.post(f"/api/imports?workspace_id={workspace_id}&project_id={second_project['id']}", files={"file": ("sales.csv", b"id,value\n1,10\n", "text/csv")}).json()

    response = client.get(f"/api/datasets/{sales['dataset']['id']}/insight?project_id={first_project['id']}")

    assert response.status_code == 404
    assert response.json()["detail"] == "Dataset not found in selected project"


def test_project_insight_api_persists_verified_evidence_and_lists_it():
    client = TestClient(app)
    workspace_id = str(uuid4())
    company = client.post(f"/api/workspaces/{workspace_id}/companies", json={"name": "DöngürÇingin"}).json()
    project = client.post(f"/api/workspaces/{workspace_id}/companies/{company['id']}/projects", json={"name": "Satış"}).json()
    csv = b"campaign_id,sales\n" + b"\n".join(f"{index},{index * 10}".encode() for index in range(1, 11)) + b"\n"
    dataset = client.post(
        f"/api/imports?workspace_id={workspace_id}&project_id={project['id']}",
        files={"file": ("sales.csv", csv, "text/csv")},
    ).json()

    created = client.post(
        f"/api/workspaces/{workspace_id}/projects/{project['id']}/datasets/{dataset['dataset']['id']}/insights",
        json={},
    )
    listed = client.get(f"/api/workspaces/{workspace_id}/projects/{project['id']}/insights")

    assert created.status_code == 201
    assert created.json()["result"]["status"] == "VERIFIED"
    assert created.json()["evidence"]["summary"]["metric"] == "sales"
    assert listed.status_code == 200
    assert listed.json()["items"] == [created.json()]


@pytest.mark.skipif(not getenv("DATABASE_URL"), reason="Requires container PostgreSQL")
def test_postgres_company_projects_are_persistent_and_workspace_scoped():
    engine = create_database_engine(getenv("DATABASE_URL"))
    workspaces = PostgresWorkspaceRepository(engine)
    first = workspaces.create_workspace("Company project integration")
    second = workspaces.create_workspace("Other workspace")
    repository = PostgresCompanyProjectRepository(engine)
    company = repository.create_company(first.id, "DöngürÇingin")
    project = repository.create_project(first.id, company.id, "Stok analizi", "Stok kapsamını incele")
    dataset = PostgresDatasetRepository(engine).create_dataset(first.id, "stock.csv", project_id=project.id)

    assert repository.project_count(first.id, company.id) == 1
    assert repository.list_projects(first.id, company.id) == [project]
    with engine.connect() as connection:
        persisted_project_id = connection.exec_driver_sql(
            "SELECT project_id FROM datasets WHERE id = %s", (dataset.id,)
        ).scalar_one()
    assert str(persisted_project_id) == project.id
    repository.delete_project(first.id, project.id)
    with engine.connect() as connection:
        deleted_dataset = connection.exec_driver_sql("SELECT id FROM datasets WHERE id = %s", (dataset.id,)).scalar_one_or_none()
    assert deleted_dataset is None
    with pytest.raises(KeyError):
        repository.list_projects(second.id, company.id)
