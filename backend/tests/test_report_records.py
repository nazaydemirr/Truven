from app.models.exports import ExportRepository
from app.main import EXPORTS, PERSISTENT_COMPANY_PROJECTS, app
from app.models.exports import PostgresExportRepository
from fastapi.testclient import TestClient
from uuid import uuid4


def test_export_repository_lists_records_only_for_the_selected_project():
    exports = ExportRepository()
    first = exports.create("ws_1", "prj_sales", "Kanıt raporu", "PDF", "COMPLETED")
    exports.create("ws_1", "prj_stock", "Stok raporu", "PDF", "COMPLETED")

    assert exports.list_for_project("ws_1", "prj_sales") == [first]


def test_project_export_api_returns_only_selected_project_records():
    client = TestClient(app)
    workspace_id = str(uuid4())
    company = client.post(f"/api/workspaces/{workspace_id}/companies", json={"name": "Rapor şirketi"}).json()
    first = client.post(f"/api/workspaces/{workspace_id}/companies/{company['id']}/projects", json={"name": "Satış"}).json()
    second = client.post(f"/api/workspaces/{workspace_id}/companies/{company['id']}/projects", json={"name": "Stok"}).json()
    repository = PostgresExportRepository(PERSISTENT_COMPANY_PROJECTS.engine) if PERSISTENT_COMPANY_PROJECTS else EXPORTS
    record = repository.create(workspace_id, first["id"], "Satış raporu", "PDF", "COMPLETED")
    repository.create(workspace_id, second["id"], "Stok raporu", "PDF", "COMPLETED")

    response = client.get(f"/api/workspaces/{workspace_id}/projects/{first['id']}/exports")

    assert response.status_code == 200
    assert response.json()["items"][0]["id"] == record.id
