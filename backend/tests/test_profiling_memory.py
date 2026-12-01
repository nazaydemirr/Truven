from app.services.memory import WorkspaceMemory, PostgresWorkspaceMemory
from app.services.profiling import profile_columns
from app.db import create_database_engine
from app.models.identity import PostgresWorkspaceRepository
from os import getenv
import pytest


def test_profile_detects_identifier_and_month_granularity():
    profile = profile_columns(
        ["müşteri_no", "işlem_tarihi", "ciro"],
        [{"müşteri_no": "C-1", "işlem_tarihi": "2026-01-01", "ciro": "120"}],
    )

    assert profile["candidate_keys"] == ["müşteri_no"]
    assert profile["time_granularity"] == "month"


def test_workspace_memory_does_not_reuse_mapping_across_workspaces():
    memory = WorkspaceMemory()
    memory.save("ws_1", "Müş. No", "customer_id", confidence=0.95, rationale="onaylı eşleme")

    assert memory.find("ws_1", "Müş. No").target == "customer_id"
    assert memory.find("ws_2", "Müş. No") is None


def test_profile_reports_type_missing_and_duplicate_signals():
    profile = profile_columns(
        ["müşteri_no", "ciro"],
        [{"müşteri_no": "C-1", "ciro": "120"}, {"müşteri_no": "C-1", "ciro": ""}, {"müşteri_no": "C-1", "ciro": ""}],
    )

    assert profile["columns"]["ciro"]["type"] == "metric"
    assert profile["columns"]["ciro"]["missing_count"] == 2
    assert profile["duplicate_row_count"] == 1


def test_workspace_memory_records_audit_event_when_mapping_is_reused():
    memory = WorkspaceMemory()
    memory.save("ws_1", "Müş. No", "customer_id", confidence=0.95, rationale="onaylı eşleme")

    memory.find("ws_1", "Müş. No")

    assert memory.audit_events == [{"workspace_id": "ws_1", "action": "workspace_memory.reused", "source": "Müş. No"}]


@pytest.mark.skipif(not getenv("DATABASE_URL"), reason="Requires container PostgreSQL")
def test_postgres_memory_persists_mapping_inside_its_workspace():
    engine = create_database_engine(getenv("DATABASE_URL"))
    workspace = PostgresWorkspaceRepository(engine).create_workspace("Memory integration")
    memory = PostgresWorkspaceMemory(engine)

    memory.save(workspace.id, "Müş. No", "customer_id", confidence=0.95, rationale="onaylı eşleme")

    assert memory.find(workspace.id, "Müş. No").target == "customer_id"
    with engine.connect() as connection:
        action = connection.exec_driver_sql(
            "SELECT action FROM audit_events WHERE workspace_id = %s ORDER BY occurred_at DESC LIMIT 1", (workspace.id,)
        ).scalar_one()

    assert action == "workspace_memory.reused"
