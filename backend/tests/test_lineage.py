from app.models.datasets import DatasetRepository, PostgresDatasetRepository
from app.models.identity import PostgresWorkspaceRepository
from app.models.companies import PostgresCompanyProjectRepository
from app.models.analysis import InsightRepository, PostgresToolRunRepository
from app.models.workflow import WorkflowRepository, PostgresWorkflowRepository
from app.db import create_database_engine
from os import getenv
from uuid import uuid4
import pytest


def test_clean_version_keeps_raw_version_immutable_and_links_parent():
    repository = DatasetRepository()
    dataset = repository.create_dataset(workspace_id="ws_1", name="Sales")
    raw_version = repository.create_raw_version(
        dataset_id=dataset.id,
        storage_ref="raw/sales.csv",
        row_count=2,
    )

    clean_version = repository.create_clean_version(
        dataset_id=dataset.id,
        parent_version_id=raw_version.id,
        storage_ref="clean/sales-v2.parquet",
        row_count=1,
        operation_id="remove-duplicates",
    )

    assert raw_version.row_count == 2
    assert raw_version.parent_version_id is None
    assert clean_version.parent_version_id == raw_version.id
    assert clean_version.operation_id == "remove-duplicates"


def test_retry_with_same_idempotency_key_returns_existing_clean_version():
    repository = DatasetRepository()
    dataset = repository.create_dataset(workspace_id="ws_1", name="Sales")
    raw_version = repository.create_raw_version(dataset.id, "raw/sales.csv", 2)

    first = repository.create_clean_version(
        dataset.id, raw_version.id, "clean/sales.parquet", 1, "remove-duplicates", idempotency_key="job_1:clean"
    )
    retried = repository.create_clean_version(
        dataset.id, raw_version.id, "clean/sales.parquet", 1, "remove-duplicates", idempotency_key="job_1:clean"
    )

    assert retried.id == first.id


def test_insight_without_evidence_cannot_be_published():
    repository = InsightRepository()

    with pytest.raises(ValueError, match="evidence"):
        repository.publish(workspace_id="ws_1", title="Unsupported claim", evidence_refs=[])


def test_review_resume_keeps_saved_checkpoint():
    repository = WorkflowRepository()
    job = repository.create_job(workspace_id="ws_1", dataset_version_ids=["dsv_1"])
    repository.transition(job.id, "RUNNING")
    repository.save_checkpoint(job.id, "checkpoint://cleaning/step-4")
    repository.transition(job.id, "WAITING_FOR_REVIEW")

    resumed = repository.transition(job.id, "RUNNING")

    assert resumed.state == "RUNNING"
    assert resumed.checkpoint_ref == "checkpoint://cleaning/step-4"


def test_workflow_job_records_user_visible_current_step():
    repository = WorkflowRepository()
    job = repository.create_job(workspace_id="ws_1", dataset_version_ids=["dsv_1"], current_step="agentic-analysis")

    assert job.current_step == "agentic-analysis"
    assert repository.get(job.id).current_step == "agentic-analysis"


def test_workflow_job_updates_user_visible_current_step():
    repository = WorkflowRepository()
    job = repository.create_job(workspace_id="ws_1", dataset_version_ids=["dsv_1"], current_step="analysis-planning")
    repository.transition(job.id, "RUNNING")

    updated = repository.update_step(job.id, "analysis-evidence")

    assert updated.state == "RUNNING"
    assert updated.current_step == "analysis-evidence"
    assert repository.get(job.id).current_step == "analysis-evidence"


def test_workflow_job_records_parent_and_group_identity():
    repository = WorkflowRepository()
    parent = repository.create_job(workspace_id="ws_1", dataset_version_ids=["dsv_parent"], current_step="project-analysis-planning")
    child = repository.create_job(workspace_id="ws_1", dataset_version_ids=["dsv_child"], current_step="analysis-planning", parent_job_id=parent.id, job_group_id=parent.job_group_id)

    assert parent.parent_job_id is None
    assert parent.job_group_id == parent.id
    assert child.parent_job_id == parent.id
    assert child.job_group_id == parent.job_group_id
    assert repository.get(child.id).parent_job_id == parent.id


@pytest.mark.skipif(not getenv("DATABASE_URL"), reason="Requires container PostgreSQL")
def test_postgres_contains_dataset_workflow_and_evidence_schema():
    engine = create_database_engine(getenv("DATABASE_URL"))
    expected_tables = {
        "imports", "source_files", "datasets", "dataset_versions", "dataset_sheets",
        "transformations", "lineage_edges", "analysis_jobs", "workflow_checkpoints",
        "job_events", "review_items", "review_decisions", "tool_runs",
        "evidence_packages", "insights", "connection_candidates",
    }

    with engine.connect() as connection:
        rows = connection.exec_driver_sql(
            "SELECT tablename FROM pg_tables WHERE schemaname = 'public'"
        ).fetchall()

    assert expected_tables.issubset({row[0] for row in rows})


@pytest.mark.skipif(not getenv("DATABASE_URL"), reason="Requires container PostgreSQL")
def test_postgres_dataset_versions_preserve_lineage_and_idempotency():
    engine = create_database_engine(getenv("DATABASE_URL"))
    workspace = PostgresWorkspaceRepository(engine).create_workspace("Lineage integration")
    projects = PostgresCompanyProjectRepository(engine)
    company = projects.create_company(workspace.id, "Lineage")
    project = projects.create_project(workspace.id, company.id, "Sales", None)
    repository = PostgresDatasetRepository(engine)
    dataset = repository.create_dataset(workspace.id, "Sales", project.id)
    raw_version = repository.create_raw_version(dataset.id, "raw/sales.csv", 2)

    first = repository.create_clean_version(
        dataset.id, raw_version.id, "clean/sales.parquet", 1, "remove-duplicates", idempotency_key="clean-step"
    )
    retried = repository.create_clean_version(
        dataset.id, raw_version.id, "clean/sales.parquet", 1, "remove-duplicates", idempotency_key="clean-step"
    )

    assert first.parent_version_id == raw_version.id
    assert retried.id == first.id
    assert repository.get_version(first.id) == first
    assert repository.get_version_for_project(workspace.id, project.id, first.id) == first
    assert repository.get_raw_version_for_project(workspace.id, project.id, dataset.id) == raw_version
    for workspace_id, project_id in [(str(uuid4()), project.id), (workspace.id, str(uuid4()))]:
        with pytest.raises(KeyError):
            repository.get_version_for_project(workspace_id, project_id, first.id)
        with pytest.raises(KeyError):
            repository.get_raw_version_for_project(workspace_id, project_id, dataset.id)
    with pytest.raises(KeyError):
        repository.get_version(str(uuid4()))
    with pytest.raises(KeyError):
        repository.get_version_for_project(workspace.id, project.id, str(uuid4()))
    with pytest.raises(KeyError):
        repository.get_raw_version_for_project(workspace.id, project.id, str(uuid4()))
    engine.dispose()


@pytest.mark.skipif(not getenv("DATABASE_URL"), reason="Requires container PostgreSQL")
def test_postgres_tool_runs_persist_versioned_arguments_and_result_references():
    engine = create_database_engine(getenv("DATABASE_URL"))
    workspace = PostgresWorkspaceRepository(engine).create_workspace("Tool run integration")
    job = PostgresWorkflowRepository(engine).create_job(workspace.id, ["dsv_1"], "tool-run-integration")

    record = PostgresToolRunRepository(engine).record(
        workspace.id, job.id,
        [{"tool": "trend.v1", "arguments": {"column": "sales"}, "result_ref": "analysis/tool-run.json"}],
    )[0]

    assert record.tool_name == "trend.v1"
    assert record.arguments == {"column": "sales"}
    assert record.result_ref == "analysis/tool-run.json"


@pytest.mark.skipif(not getenv("DATABASE_URL"), reason="Requires container PostgreSQL")
def test_postgres_workflow_resumes_from_review_with_checkpoint():
    engine = create_database_engine(getenv("DATABASE_URL"))
    workspace = PostgresWorkspaceRepository(engine).create_workspace("Workflow integration")
    repository = PostgresWorkflowRepository(engine)
    job = repository.create_job(workspace.id, ["dsv_1"], idempotency_key="analysis-1")
    repository.transition(job.id, "RUNNING")
    repository.save_checkpoint(job.id, "checkpoint://review/step-2")
    repository.transition(job.id, "WAITING_FOR_REVIEW")

    resumed = repository.transition(job.id, "RUNNING")

    assert resumed.state == "RUNNING"
    assert resumed.checkpoint_ref == "checkpoint://review/step-2"
