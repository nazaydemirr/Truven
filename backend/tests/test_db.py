from sqlalchemy import create_engine

from app.db import database_is_ready
from app.db import normalize_database_url
from app.db import migration_files
from app.db import run_migrations
from app.db import legacy_migration_names
from app.migrate import main as migrate_main


def test_database_readiness_uses_a_real_sql_connection():
    engine = create_engine("sqlite+pysqlite:///:memory:")

    assert database_is_ready(engine) is True


def test_migrations_are_loaded_in_filename_order():
    migrations = migration_files()

    assert [migration.name for migration in migrations] == [
        "001_identity.sql",
        "002_data_workflow_lineage.sql",
        "003_workspace_memory.sql",
        "004_profiles_quality.sql",
        "005_companies_projects.sql",
        "006_review_project_scope.sql",
        "007_exports.sql",
        "008_export_artifact_ref.sql",
        "009_project_analysis_records.sql",
        "010_analysis_job_projects.sql",
        "011_review_detail.sql",
        "012_repair_evidence_package_project_scope.sql",
        "013_ai_explanations.sql",
        "014_ai_explanation_question.sql",
        "015_project_deletion_cascades.sql",
        "015_workflow_failure_code.sql",
        "016_allow_zip_exports.sql",
        "017_workflow_job_groups.sql",
        "018_workflow_job_leases.sql",
    ]


def test_migration_runner_records_only_unapplied_migrations():
    class FakeConnection:
        def __init__(self):
            self.executed = []

        def execute(self, statement, values=None):
            self.executed.append((str(statement), values))
            if "SELECT name FROM schema_migrations" in str(statement):
                return type("Rows", (), {"scalars": lambda _: type("Values", (), {"all": lambda __: ["001_identity.sql"]})()})()

    class FakeBegin:
        def __init__(self, connection):
            self.connection = connection

        def __enter__(self):
            return self.connection

        def __exit__(self, *_):
            return None

    class FakeEngine:
        def __init__(self):
            self.connection = FakeConnection()

        def begin(self):
            return FakeBegin(self.connection)

    applied = run_migrations(FakeEngine())

    assert applied == [
        "002_data_workflow_lineage.sql",
        "003_workspace_memory.sql",
        "004_profiles_quality.sql",
        "005_companies_projects.sql",
        "006_review_project_scope.sql",
        "007_exports.sql",
        "008_export_artifact_ref.sql",
        "009_project_analysis_records.sql",
        "010_analysis_job_projects.sql",
        "011_review_detail.sql",
        "012_repair_evidence_package_project_scope.sql",
        "013_ai_explanations.sql",
        "014_ai_explanation_question.sql",
        "015_project_deletion_cascades.sql",
        "015_workflow_failure_code.sql",
        "016_allow_zip_exports.sql",
        "017_workflow_job_groups.sql",
        "018_workflow_job_leases.sql",
    ]


def test_legacy_schema_marker_only_accepts_migrations_with_their_anchor_table():
    assert legacy_migration_names({"users", "analysis_jobs"}) == ["001_identity.sql", "002_data_workflow_lineage.sql"]


def test_migration_entrypoint_is_exposed_for_compose_startup():
    assert callable(migrate_main)


def test_postgresql_url_is_normalized_to_the_installed_psycopg_driver():
    assert normalize_database_url("postgresql://truven:secret@postgres:5432/truven") == "postgresql+psycopg://truven:secret@postgres:5432/truven"
