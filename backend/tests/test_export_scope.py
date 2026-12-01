import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.pool import StaticPool

from app import main
from app.models.exports import PostgresExportRepository


@pytest.mark.parametrize("workspace,project,export_id", [
    ("workspace", "project", "missing"),
    ("workspace", "other-project", "export"),
    ("other-workspace", "project", "export"),
])
def test_persistent_export_download_returns_404_without_reading_an_out_of_scope_object(
    monkeypatch, workspace, project, export_id
):
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    with engine.begin() as connection:
        connection.execute(text("CREATE TABLE exports (id TEXT, workspace_id TEXT, project_id TEXT, "
                                "name TEXT, export_type TEXT, state TEXT, created_at TEXT, storage_ref TEXT)"))
        connection.execute(text("INSERT INTO exports VALUES "
                                "('export','workspace','project','Report','PDF','COMPLETED','now','private/object')"))
    monkeypatch.setattr(main, "export_repository", lambda: PostgresExportRepository(engine))

    class StorageMustNotBeRead:
        def get(self, _ref):
            raise AssertionError("Out-of-scope downloads must never read artifact content")

    monkeypatch.setattr(main, "OBJECT_STORAGE", StorageMustNotBeRead())
    try:
        response = TestClient(main.app).get(
            f"/api/workspaces/{workspace}/projects/{project}/exports/{export_id}/download"
        )
        assert response.status_code == 404
        assert response.json() == {"detail": "Export not found"}
    finally:
        engine.dispose()
