from app.models.workflow import WorkflowRepository, PostgresWorkflowRepository
from app.models.identity import PostgresWorkspaceRepository
from app.db import create_database_engine
from app.services.reviews import ReviewService, PostgresReviewService, ReviewItem
from app.security.auth import BearerTokenAuthenticator
from app.security.authorization import WorkspaceAccessPolicy
from fastapi.testclient import TestClient
from app.main import app
from app.main import CONNECTIONS, REVIEW_WORKFLOWS, REVIEWS
from os import getenv
import pytest
from app import main


@pytest.fixture(autouse=True)
def isolate_memory_review_api(monkeypatch):
    """Keep unit-level API examples independent from the durable provider."""
    monkeypatch.setattr(main, "PERSISTENT_REVIEW_SERVICE", None)
    monkeypatch.setattr(main, "PERSISTENT_COMPANY_PROJECTS", None)


def test_review_item_defaults_to_an_empty_detail_object():
    item = ReviewItem("review-1", "workspace-1", "job-1", "dataset-1:column", "PENDING")

    assert item.detail == {}


def test_review_api_uses_the_persistent_review_service_when_available(monkeypatch):
    from app import main

    class Workflows:
        def create_job(self, workspace_id, dataset_version_ids):
            return type("Job", (), {"id": "persistent-job"})()

        def transition(self, job_id, state):
            assert job_id == "persistent-job"

        def save_checkpoint(self, job_id, checkpoint_ref):
            assert job_id == "persistent-job"

    class PersistentReviews:
        _workflows = Workflows()

        def __init__(self):
            self.created = []

        def create(self, workspace_id, job_id, subject_ref, project_id, detail):
            self.created.append((workspace_id, job_id, subject_ref, project_id, detail))
            return ReviewItem("persistent-review", workspace_id, job_id, subject_ref, "PENDING", project_id, detail)

    persistent_reviews = PersistentReviews()
    monkeypatch.setattr(main, "PERSISTENT_REVIEW_SERVICE", persistent_reviews)
    client = TestClient(app)

    response = client.post("/api/reviews", json={"workspace_id": "ws_persistent", "subject_ref": "version-1:sales", "detail": {"reason": "Eşleştirme belirsiz"}})

    assert response.status_code == 201
    assert response.json()["id"] == "persistent-review"
    assert persistent_reviews.created == [("ws_persistent", "persistent-job", "version-1:sales", None, {"reason": "Eşleştirme belirsiz"})]


def test_approve_review_resumes_waiting_job_from_its_checkpoint():
    jobs = WorkflowRepository()
    job = jobs.create_job("ws_1", ["dsv_1"])
    jobs.transition(job.id, "RUNNING")
    jobs.save_checkpoint(job.id, "checkpoint://cleaning/metric-format")
    jobs.transition(job.id, "WAITING_FOR_REVIEW")
    reviews = ReviewService(jobs)
    item = reviews.create(workspace_id="ws_1", job_id=job.id, subject_ref="dsv_1:amount")

    decision = reviews.approve(item.id, actor_id="user_1")

    assert decision.decision == "APPROVE"
    assert jobs._get(job.id).state == "RUNNING"
    assert jobs._get(job.id).checkpoint_ref == "checkpoint://cleaning/metric-format"


def test_reject_review_preserves_waiting_checkpoint_without_resuming_job():
    jobs = WorkflowRepository()
    job = jobs.create_job("ws_1", ["dsv_1"])
    jobs.transition(job.id, "RUNNING")
    jobs.save_checkpoint(job.id, "checkpoint://cleaning/metric-format")
    jobs.transition(job.id, "WAITING_FOR_REVIEW")
    reviews = ReviewService(jobs)
    item = reviews.create(workspace_id="ws_1", job_id=job.id, subject_ref="dsv_1:amount")

    decision = reviews.reject(item.id, actor_id="user_1")

    assert decision.decision == "REJECT"
    assert jobs._get(job.id).state == "WAITING_FOR_REVIEW"
    assert jobs._get(job.id).checkpoint_ref == "checkpoint://cleaning/metric-format"


def test_review_api_approves_item_and_returns_resumed_state(monkeypatch):
    monkeypatch.setattr(app.state, "authenticator", BearerTokenAuthenticator({"approve-token": "user_api"}))
    monkeypatch.setattr(app.state, "workspace_policy", WorkspaceAccessPolicy({("ws_api", "user_api"): "member"}))
    client = TestClient(app)
    created = client.post("/api/reviews", json={"workspace_id": "ws_api", "subject_ref": "dsv_api:amount"})

    response = client.post("/api/reviews/{0}/decisions".format(created.json()["id"]), headers={"Authorization": "Bearer approve-token"}, json={"decision": "APPROVE"})

    assert created.status_code == 201
    assert response.status_code == 200
    assert response.json()["job_state"] == "RUNNING"


def test_local_development_workspace_can_approve_from_the_browser_without_a_login_screen(monkeypatch):
    """The convenience token must work only for the fixed localhost workspace."""
    from app.main import LOCAL_DEVELOPMENT_REVIEW_TOKEN, LOCAL_WORKSPACE_ID

    monkeypatch.setattr(app.state, "authenticator", BearerTokenAuthenticator({}))
    monkeypatch.setattr(app.state, "workspace_policy", WorkspaceAccessPolicy({}))
    client = TestClient(app)
    created = client.post("/api/reviews", json={"workspace_id": LOCAL_WORKSPACE_ID, "subject_ref": "dataset:table-candidate"})

    response = client.post(
        "/api/reviews/{0}/decisions".format(created.json()["id"]),
        headers={"Authorization": "Bearer {0}".format(LOCAL_DEVELOPMENT_REVIEW_TOKEN)},
        json={"decision": "APPROVE"},
    )

    assert response.status_code == 200
    assert response.json()["decision"] == "APPROVE"


def test_review_api_accepts_structured_edit_and_resumes_from_checkpoint(monkeypatch):
    monkeypatch.setattr(app.state, "authenticator", BearerTokenAuthenticator({"edit-token": "user_edit"}))
    monkeypatch.setattr(app.state, "workspace_policy", WorkspaceAccessPolicy({("ws_edit", "user_edit"): "member"}))
    client = TestClient(app)
    created = client.post("/api/reviews", json={"workspace_id": "ws_edit", "subject_ref": "dsv_edit:amount"})

    response = client.post(
        "/api/reviews/{0}/decisions".format(created.json()["id"]),
        headers={"Authorization": "Bearer edit-token"},
        json={"decision": "EDIT", "payload": {"decimal_separator": ","}},
    )

    assert response.status_code == 200
    assert response.json()["decision"] == "EDIT"
    assert response.json()["job_state"] == "RUNNING"


def test_review_decision_api_derives_the_actor_from_a_verified_workspace_member(monkeypatch):
    monkeypatch.setattr(app.state, "authenticator", BearerTokenAuthenticator({"review-token": "user_1"}))
    monkeypatch.setattr(app.state, "workspace_policy", WorkspaceAccessPolicy({("ws_authenticated", "user_1"): "member"}))
    client = TestClient(app)
    created = client.post("/api/reviews", json={"workspace_id": "ws_authenticated", "subject_ref": "dsv_api:amount"})

    response = client.post(
        "/api/reviews/{0}/decisions".format(created.json()["id"]),
        headers={"Authorization": "Bearer review-token"},
        json={"decision": "APPROVE"},
    )

    assert response.status_code == 200
    assert response.json()["decision"] == "APPROVE"
    assert response.json()["actor_id"] == "user_1"


def test_connection_review_decision_updates_the_connection_evidence_state(monkeypatch):
    workspace_id, project_id = "ws_connection", "prj_connection"
    candidate = CONNECTIONS.create(workspace_id, project_id, "ds_left", "ds_right", {"status": "REVIEW_REQUIRED"})
    job = REVIEW_WORKFLOWS.create_job(workspace_id, ["ds_left", "ds_right"])
    REVIEW_WORKFLOWS.transition(job.id, "RUNNING")
    REVIEW_WORKFLOWS.transition(job.id, "WAITING_FOR_REVIEW")
    item = REVIEWS.create(workspace_id, job.id, f"{candidate.id}:connection", project_id)
    monkeypatch.setattr(app.state, "authenticator", BearerTokenAuthenticator({"connection-token": "user_connection"}))
    monkeypatch.setattr(app.state, "workspace_policy", WorkspaceAccessPolicy({(workspace_id, "user_connection"): "member"}))

    response = TestClient(app).post(f"/api/reviews/{item.id}/decisions", headers={"Authorization": "Bearer connection-token"}, json={"decision": "APPROVE"})

    assert response.status_code == 200
    assert CONNECTIONS.list_for_project(workspace_id, project_id)[0].result["review_state"] == "APPROVED"


def test_review_api_lists_only_pending_items_for_the_requested_workspace(monkeypatch):
    monkeypatch.setattr(app.state, "authenticator", BearerTokenAuthenticator({"list-token": "user_list"}))
    monkeypatch.setattr(app.state, "workspace_policy", WorkspaceAccessPolicy({("ws_list", "user_list"): "member"}))
    client = TestClient(app)
    pending = client.post("/api/reviews", json={"workspace_id": "ws_list", "subject_ref": "dsv_list:amount"}).json()
    decided = client.post("/api/reviews", json={"workspace_id": "ws_list", "subject_ref": "dsv_list:city"}).json()
    client.post("/api/reviews/{0}/decisions".format(decided["id"]), headers={"Authorization": "Bearer list-token"}, json={"decision": "REJECT"})

    response = client.get("/api/workspaces/ws_list/reviews")

    assert response.status_code == 200
    assert response.json()["items"] == [{"id": pending["id"], "subject_ref": "dsv_list:amount", "state": "PENDING", "detail": {}}]


@pytest.mark.skipif(not getenv("DATABASE_URL"), reason="Requires container PostgreSQL")
def test_postgres_review_approval_persists_decision_audit_and_resume():
    engine = create_database_engine(getenv("DATABASE_URL"))
    identity = PostgresWorkspaceRepository(engine)
    workspace = identity.create_workspace("Review integration")
    actor = identity.create_user("reviewer-{0}".format(workspace.id))
    workflows = PostgresWorkflowRepository(engine)
    job = workflows.create_job(workspace.id, ["dsv_1"], "review-flow")
    workflows.transition(job.id, "RUNNING")
    workflows.save_checkpoint(job.id, "checkpoint://review/metric")
    workflows.transition(job.id, "WAITING_FOR_REVIEW")
    reviews = PostgresReviewService(engine, workflows)
    item = reviews.create(workspace.id, job.id, "dsv_1:amount")

    decision = reviews.approve(item.id, actor.id)

    assert decision.decision == "APPROVE"
    assert workflows.transition(job.id, "COMPLETED").checkpoint_ref == "checkpoint://review/metric"
    with engine.connect() as connection:
        action = connection.exec_driver_sql(
            "SELECT action FROM audit_events WHERE workspace_id = %s ORDER BY occurred_at DESC LIMIT 1", (workspace.id,)
        ).scalar_one()
    assert action == "review.approved"


@pytest.mark.skipif(not getenv("DATABASE_URL"), reason="Requires container PostgreSQL")
def test_postgres_review_edit_persists_payload_and_resumes_waiting_job():
    engine = create_database_engine(getenv("DATABASE_URL"))
    identity = PostgresWorkspaceRepository(engine)
    workspace = identity.create_workspace("Review edit integration")
    actor = identity.create_user("editor-{0}".format(workspace.id))
    workflows = PostgresWorkflowRepository(engine)
    job = workflows.create_job(workspace.id, ["dsv_2"], "review-edit-flow")
    workflows.transition(job.id, "RUNNING")
    workflows.save_checkpoint(job.id, "checkpoint://review/metric-edit")
    workflows.transition(job.id, "WAITING_FOR_REVIEW")
    reviews = PostgresReviewService(engine, workflows)
    item = reviews.create(workspace.id, job.id, "dsv_2:amount")

    decision = reviews.edit(item.id, actor.id, {"decimal_separator": ","})

    assert decision.payload == {"decimal_separator": ","}
    assert workflows.transition(job.id, "COMPLETED").checkpoint_ref == "checkpoint://review/metric-edit"
    with engine.connect() as connection:
        payload = connection.exec_driver_sql(
            "SELECT payload FROM review_decisions WHERE review_item_id = %s", (item.id,)
        ).scalar_one()
        action = connection.exec_driver_sql(
            "SELECT action FROM audit_events WHERE workspace_id = %s ORDER BY occurred_at DESC LIMIT 1", (workspace.id,)
        ).scalar_one()
    assert payload == {"decimal_separator": ","}
    assert action == "review.edited"
