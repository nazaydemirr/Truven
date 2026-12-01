from pathlib import Path

from sqlalchemy import create_engine, text


def normalize_database_url(database_url: str) -> str:
    if database_url.startswith("postgresql://"):
        return "postgresql+psycopg://" + database_url.removeprefix("postgresql://")
    return database_url


def create_database_engine(database_url: str):
    return create_engine(normalize_database_url(database_url), pool_pre_ping=True)


def database_is_ready(engine) -> bool:
    with engine.connect() as connection:
        return connection.execute(text("SELECT 1")).scalar_one() == 1


def migration_files():
    return sorted((Path(__file__).resolve().parent.parent / "migrations").glob("*.sql"))


def legacy_migration_names(existing_tables):
    anchors = {
        "001_identity.sql": "users",
        "002_data_workflow_lineage.sql": "analysis_jobs",
        "003_workspace_memory.sql": "workspace_memory_entries",
    }
    return [name for name, anchor in anchors.items() if anchor in existing_tables]


def run_migrations(engine):
    """Apply each SQL migration once and retain an audit-friendly local migration ledger."""
    applied_now = []
    with engine.begin() as connection:
        connection.execute(
            text("CREATE TABLE IF NOT EXISTS schema_migrations (name TEXT PRIMARY KEY, applied_at TIMESTAMPTZ NOT NULL DEFAULT now())")
        )
        applied = set(connection.execute(text("SELECT name FROM schema_migrations")).scalars().all())
        if not applied:
            existing_tables = set(
                connection.execute(
                    text("SELECT tablename FROM pg_tables WHERE schemaname = 'public'")
                ).scalars().all()
            )
            for name in legacy_migration_names(existing_tables):
                connection.execute(text("INSERT INTO schema_migrations (name) VALUES (:name)"), {"name": name})
            applied = set(connection.execute(text("SELECT name FROM schema_migrations")).scalars().all())
        for migration in migration_files():
            if migration.name in applied:
                continue
            for statement in migration.read_text(encoding="utf-8").split(";"):
                if statement.strip():
                    connection.execute(text(statement))
            connection.execute(text("INSERT INTO schema_migrations (name) VALUES (:name)"), {"name": migration.name})
            applied_now.append(migration.name)
    return applied_now
