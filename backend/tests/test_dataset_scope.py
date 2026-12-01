"""Exercise missing-record behavior through the real SQL dataset adapter."""
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.pool import StaticPool

from app import main
from app.models.datasets import PostgresDatasetRepository


@pytest.fixture
def datasets():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    with engine.begin() as connection:
        connection.execute(text("CREATE TABLE datasets (id TEXT, workspace_id TEXT, project_id TEXT)"))
        connection.execute(text("CREATE TABLE dataset_versions (id TEXT, dataset_id TEXT, storage_ref TEXT, "
                                "row_count INTEGER, parent_version_id TEXT, operation_id TEXT, "
                                "idempotency_key TEXT, created_at TEXT)"))
        connection.execute(text("INSERT INTO datasets VALUES ('dataset','workspace','project')"))
        connection.execute(text("INSERT INTO dataset_versions VALUES "
                                "('raw','dataset','private/raw.csv',2,NULL,NULL,NULL,'2026-10-28'), "
                                "('clean','dataset','private/clean.csv',1,'raw','cleaning.v1','clean-key','2026-10-28')"))
    yield PostgresDatasetRepository(engine)
    engine.dispose()


@pytest.mark.parametrize("workspace,project,dataset,version", [
    ("workspace", "project", "missing", "missing"),
    ("workspace", "other-project", "dataset", "clean"),
    ("other-workspace", "project", "dataset", "clean"),
])
@pytest.mark.parametrize("route", ["summary", "retry", "export", "export-job"])
def test_missing_or_out_of_scope_sql_dataset_returns_404_before_side_effects(
    monkeypatch, datasets, workspace, project, dataset, version, route
):
    def forbidden(*args, **kwargs):
        pytest.fail("A missing or out-of-scope dataset must not read files, write files or dispatch jobs")

    # The project exists; the SQL adapter must enforce the dataset/version scope.
    monkeypatch.setattr(main, "company_project_repository", lambda: SimpleNamespace(get_project=lambda *_: None))
    monkeypatch.setattr(main, "PERSISTENT_IMPORT_WORKFLOW", SimpleNamespace(_datasets=datasets, dispatch=forbidden))
    monkeypatch.setattr(main, "OBJECT_STORAGE", SimpleNamespace(get=forbidden, put=forbidden))
    monkeypatch.setattr(main.REVIEW_WORKFLOWS, "create_job", forbidden)
    base = f"/api/workspaces/{workspace}/projects/{project}"
    with TestClient(main.app, raise_server_exceptions=False) as client:
        if route == "summary":
            response = client.get(f"{base}/datasets/{dataset}/cleaning-summary")
        elif route == "retry":
            response = client.post(f"{base}/datasets/{dataset}/retry-import")
        else:
            suffix = "/jobs" if route == "export-job" else ""
            response = client.post(f"{base}/dataset-versions/{version}/exports/CSV{suffix}", json={"name": "Report"})
    assert response.status_code == 404
    detail = "Clean dataset version" if route.startswith("export") else "Dataset"
    assert response.json() == {"detail": f"{detail} not found in selected project"}


def test_missing_sql_version_uses_the_same_key_error_contract_as_memory(datasets):
    with pytest.raises(KeyError):
        datasets.get_version("missing")


def test_existing_dataset_without_a_raw_version_is_not_a_successful_lookup(datasets):
    with datasets.engine.begin() as connection:
        connection.execute(text("DELETE FROM dataset_versions WHERE parent_version_id IS NULL"))
    with pytest.raises(KeyError):
        datasets.get_raw_version_for_project("workspace", "project", "dataset")
