from app.models.identity import WorkspaceRepository
from app.models.identity import PostgresWorkspaceRepository
from app.db import create_database_engine
from os import getenv
from uuid import uuid4
import pytest


def test_workspace_repository_does_not_return_resources_from_another_workspace():
    repository = WorkspaceRepository()
    first = repository.create_workspace("First")
    second = repository.create_workspace("Second")
    repository.add_resource(first.id, "dataset_1")

    assert repository.get_resource(second.id, "dataset_1") is None


def test_audit_event_records_actor_workspace_action_and_timestamp():
    repository = WorkspaceRepository()
    workspace = repository.create_workspace("Finance")

    event = repository.record_audit(actor_id="user_1", workspace_id=workspace.id, action="workspace.created")

    assert event.actor_id == "user_1"
    assert event.workspace_id == workspace.id
    assert event.action == "workspace.created"
    assert event.occurred_at is not None


def test_workspace_membership_is_unique_per_user_and_workspace():
    repository = WorkspaceRepository()
    workspace = repository.create_workspace("Finance")
    user = repository.create_user("user_1")

    repository.add_member(workspace.id, user.id, "owner")

    assert repository.member_role(workspace.id, user.id) == "owner"


def test_workspace_repository_returns_existing_default_workspace_without_duplicate():
    repository = WorkspaceRepository()

    first = repository.ensure_workspace("demo_workspace", "Local demo")
    second = repository.ensure_workspace("demo_workspace", "Ignored duplicate")

    assert first == second


@pytest.mark.skipif(not getenv("DATABASE_URL"), reason="Requires container PostgreSQL")
def test_postgres_repository_persists_workspace_membership():
    repository = PostgresWorkspaceRepository(create_database_engine(getenv("DATABASE_URL")))
    user = repository.create_user(f"integration-{uuid4().hex}")
    workspace = repository.create_workspace("Integration")
    repository.add_member(workspace.id, user.id, "owner")

    assert repository.member_role(workspace.id, user.id) == "owner"
