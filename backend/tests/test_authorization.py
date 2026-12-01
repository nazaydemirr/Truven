import pytest
from fastapi.testclient import TestClient

from app.security.auth import AuthenticationError, BearerTokenAuthenticator
from app.security.authorization import AuthorizationError, WorkspaceAccessPolicy
from app.main import app
from app import main
from app.config import load_settings


def test_invalid_bearer_token_is_rejected():
    authenticator = BearerTokenAuthenticator({"valid-token": "user_1"})

    with pytest.raises(AuthenticationError):
        authenticator.authenticate("Bearer invalid-token")


def test_workspace_policy_rejects_user_without_membership():
    policy = WorkspaceAccessPolicy({("ws_1", "user_1"): "member"})

    with pytest.raises(AuthorizationError):
        policy.require_member(workspace_id="ws_2", user_id="user_1")


def test_authenticator_token_subjects_are_loaded_from_the_environment(monkeypatch):
    monkeypatch.setenv("TRUVEN_AUTH_TOKEN_SUBJECTS_JSON", '{"local-review-token":"user_1"}')

    assert load_settings().auth_token_subjects == {"local-review-token": "user_1"}


def test_persistent_review_authorization_reads_the_workspace_membership_from_postgres(monkeypatch):
    class WorkspaceRepository:
        def member_role(self, workspace_id, user_id):
            assert (workspace_id, user_id) == ("ws_1", "user_1")
            return "member"

    monkeypatch.setattr(app.state, "authenticator", BearerTokenAuthenticator({"valid-token": "user_1"}))
    monkeypatch.setattr(app.state, "workspace_policy", WorkspaceAccessPolicy({}))
    monkeypatch.setattr(main, "PERSISTENT_COMPANY_PROJECTS", type("Projects", (), {"engine": object()})())
    monkeypatch.setattr(main, "PostgresWorkspaceRepository", lambda _engine: WorkspaceRepository())

    assert main.authenticated_workspace_user("ws_1", "Bearer valid-token").id == "user_1"


def test_workspace_access_endpoint_returns_401_then_403_for_invalid_scope():
    app.state.authenticator = BearerTokenAuthenticator({"valid-token": "user_1"})
    app.state.workspace_policy = WorkspaceAccessPolicy({("ws_1", "user_1"): "member"})
    client = TestClient(app)

    unauthenticated = client.get("/api/workspaces/ws_1/access")
    forbidden = client.get("/api/workspaces/ws_2/access", headers={"Authorization": "Bearer valid-token"})

    assert unauthenticated.status_code == 401
    assert forbidden.status_code == 403
