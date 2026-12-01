from types import SimpleNamespace
from os import getenv

import pytest
from fastapi.testclient import TestClient

from app import main
from app.models.analysis import ProjectInsightRepository
from app.models.companies import CompanyProjectRepository, PostgresCompanyProjectRepository
from app.models.exports import ExportRepository, PostgresExportRepository
from app.models.datasets import PostgresDatasetRepository
from app.models.identity import PostgresWorkspaceRepository
from app.db import create_database_engine


@pytest.mark.parametrize("pending_review", [False, True])
def test_archive_and_restore_return_the_same_scoped_summary_as_the_project_list(monkeypatch, pending_review):
    projects = CompanyProjectRepository()
    company = projects.create_company("workspace", "Company")
    project = projects.create_project("workspace", company.id, "Sales", "Compare regions")
    monkeypatch.setattr(main, "company_project_repository", lambda: projects)
    monkeypatch.setattr(main, "PERSISTENT_COMPANY_PROJECTS", None)
    monkeypatch.setattr(main, "PERSISTENT_IMPORT_WORKFLOW", None)
    monkeypatch.setattr(main, "PERSISTENT_REVIEW_SERVICE", None)
    dataset = SimpleNamespace(id="dataset", workspace_id="workspace", project_id=project.id,
                              created_at=project.created_at)
    monkeypatch.setattr(main, "DATASETS", {dataset.id: dataset})
    insights = ProjectInsightRepository()
    insights.publish("workspace", project.id, dataset.id, {"status": "VERIFIED", "evidence": {"source": "synthetic"}})
    monkeypatch.setattr(main, "PROJECT_INSIGHTS", insights)
    exports = ExportRepository()
    exports.create("workspace", project.id, "Report", "PDF", "COMPLETED")
    monkeypatch.setattr(main, "EXPORTS", exports)
    reviews = {"review": SimpleNamespace(workspace_id="workspace", project_id=project.id, state="PENDING")} if pending_review else {}
    monkeypatch.setattr(main, "REVIEWS", SimpleNamespace(_items=reviews))
    with TestClient(main.app) as client:
        list_path = f"/api/workspaces/workspace/companies/{company.id}/projects"
        before = client.get(list_path).json()["items"][0]
        assert (before["dataset_count"], before["insight_count"], before["report_count"]) == (1, 1, 1)
        assert before["review_count"] == int(pending_review)
        archived = client.patch(f"/api/workspaces/workspace/projects/{project.id}", json={"status": "ARCHIVED"})
        assert archived.status_code == 200
        assert archived.json() == dict(before, status="ARCHIVED", workspace_status="ARSIVLENDI")
        restored = client.patch(f"/api/workspaces/workspace/projects/{project.id}", json={"status": "ACTIVE"})
        assert restored.status_code == 200
        assert restored.json() == before
        assert restored.json()["workspace_status"] == ("INCELEME_GEREKLI" if pending_review else "GUNCEL")


@pytest.mark.skipif(not getenv("DATABASE_URL"), reason="Requires container PostgreSQL")
def test_postgres_status_updates_preserve_persisted_counts_and_activity():
    engine = create_database_engine(getenv("DATABASE_URL"))
    try:
        workspace = PostgresWorkspaceRepository(engine).create_workspace("Status summary integration")
        projects = PostgresCompanyProjectRepository(engine)
        company = projects.create_company(workspace.id, "Status summary")
        project = projects.create_project(workspace.id, company.id, "Sales", None)
        PostgresDatasetRepository(engine).create_dataset(workspace.id, "Sales source", project.id)
        PostgresExportRepository(engine).create(workspace.id, project.id, "Report metadata", "PDF", "COMPLETED")
        with TestClient(main.app) as client:
            before = client.get(f"/api/workspaces/{workspace.id}/companies/{company.id}/projects").json()["items"][0]
            assert before["dataset_count"] == before["report_count"] == 1
            assert before["workspace_status"] == "ANALIZE_HAZIR"
            path = f"/api/workspaces/{workspace.id}/projects/{project.id}"
            archived = client.patch(path, json={"status": "ARCHIVED"})
            assert archived.status_code == 200
            assert archived.json() == dict(before, status="ARCHIVED", workspace_status="ARSIVLENDI")
            restored = client.patch(path, json={"status": "ACTIVE"})
            assert restored.status_code == 200
            assert restored.json() == before
    finally:
        engine.dispose()
