from dataclasses import dataclass, field
import json
from typing import Dict, Optional
from uuid import uuid4
from sqlalchemy import text


@dataclass(frozen=True)
class ReviewItem:
    id: str
    workspace_id: str
    job_id: str
    subject_ref: str
    state: str
    project_id: Optional[str] = None
    detail: dict = field(default_factory=dict)


@dataclass(frozen=True)
class ReviewDecision:
    id: str
    review_item_id: str
    actor_id: str
    decision: str
    payload: dict


class ReviewService:
    """Central review object that resumes only the job waiting on its saved checkpoint."""

    def __init__(self, workflow_repository):
        self._workflows = workflow_repository
        self._items: Dict[str, ReviewItem] = {}
        self._decisions: Dict[str, ReviewDecision] = {}

    def create(self, workspace_id: str, job_id: str, subject_ref: str, project_id: Optional[str] = None, detail: Optional[dict] = None) -> ReviewItem:
        item = ReviewItem("rev_{0}".format(uuid4().hex[:12]), workspace_id, job_id, subject_ref, "PENDING", project_id, detail or {})
        self._items[item.id] = item
        return item

    def list_pending(self, workspace_id: str) -> list[ReviewItem]:
        return [item for item in self._items.values() if item.workspace_id == workspace_id and item.state == "PENDING"]

    def list_pending_for_project(self, workspace_id: str, project_id: str) -> list[ReviewItem]:
        return [item for item in self.list_pending(workspace_id) if item.project_id == project_id]

    def get_item(self, review_item_id: str) -> ReviewItem:
        return self._get_pending(review_item_id)

    def approve(self, review_item_id: str, actor_id: str) -> ReviewDecision:
        item = self._get_pending(review_item_id)
        decision = ReviewDecision("rdec_{0}".format(uuid4().hex[:12]), item.id, actor_id, "APPROVE", {})
        self._decisions[item.id] = decision
        self._items[item.id] = ReviewItem(item.id, item.workspace_id, item.job_id, item.subject_ref, "APPROVED", item.project_id, item.detail)
        self._workflows.transition(item.job_id, "RUNNING")
        return decision

    def reject(self, review_item_id: str, actor_id: str) -> ReviewDecision:
        item = self._get_pending(review_item_id)
        decision = ReviewDecision("rdec_{0}".format(uuid4().hex[:12]), item.id, actor_id, "REJECT", {})
        self._decisions[item.id] = decision
        self._items[item.id] = ReviewItem(item.id, item.workspace_id, item.job_id, item.subject_ref, "REJECTED", item.project_id, item.detail)
        return decision

    def edit(self, review_item_id: str, actor_id: str, payload: dict) -> ReviewDecision:
        if not payload:
            raise ValueError("Edit decision requires a structured payload")
        item = self._get_pending(review_item_id)
        decision = ReviewDecision("rdec_{0}".format(uuid4().hex[:12]), item.id, actor_id, "EDIT", payload)
        self._decisions[item.id] = decision
        self._items[item.id] = ReviewItem(item.id, item.workspace_id, item.job_id, item.subject_ref, "EDITED", item.project_id, item.detail)
        self._workflows.transition(item.job_id, "RUNNING")
        return decision

    def _get_pending(self, review_item_id: str) -> ReviewItem:
        item = self._items.get(review_item_id)
        if item is None:
            raise KeyError("Review item not found")
        if item.state != "PENDING":
            raise ValueError("Review item already has a decision")
        return item


class PostgresReviewService:
    """Persists individual review decisions and resumes the associated durable workflow."""

    def __init__(self, engine, workflow_repository):
        self._engine = engine
        self._workflows = workflow_repository

    def create(self, workspace_id: str, job_id: str, subject_ref: str, project_id: Optional[str] = None, detail: Optional[dict] = None) -> ReviewItem:
        item = ReviewItem(str(uuid4()), workspace_id, job_id, subject_ref, "PENDING", project_id, detail or {})
        with self._engine.begin() as connection:
            connection.execute(
                text(
                    "INSERT INTO review_items (id, workspace_id, job_id, subject_ref, state, project_id, detail) "
                    "VALUES (:id, :workspace_id, :job_id, :subject_ref, :state, :project_id, CAST(:detail AS jsonb))"
                ),
                {**item.__dict__, "detail": json.dumps(item.detail)},
            )
        return item

    def list_pending(self, workspace_id: str) -> list[ReviewItem]:
        return self._list_pending(workspace_id)

    def list_pending_for_project(self, workspace_id: str, project_id: str) -> list[ReviewItem]:
        return self._list_pending(workspace_id, project_id)

    def get_item(self, review_item_id: str) -> ReviewItem:
        with self._engine.connect() as connection:
            row = connection.execute(
                    text("SELECT id, workspace_id, job_id, subject_ref, state, project_id, detail FROM review_items WHERE id = :id"),
                {"id": review_item_id},
            ).mappings().one_or_none()
        if row is None:
            raise KeyError("Review item not found")
        if row["state"] != "PENDING":
            raise ValueError("Review item already has a decision")
        return ReviewItem(str(row["id"]), str(row["workspace_id"]), str(row["job_id"]), row["subject_ref"], row["state"], str(row["project_id"]) if row["project_id"] else None, dict(row["detail"] or {}))

    def _list_pending(self, workspace_id: str, project_id: Optional[str] = None) -> list[ReviewItem]:
        with self._engine.connect() as connection:
            rows = connection.execute(
                text(
                    "SELECT id, workspace_id, job_id, subject_ref, state, project_id, detail FROM review_items "
                    "WHERE workspace_id = :workspace_id AND state = 'PENDING' "
                    "AND (CAST(:project_id AS uuid) IS NULL OR project_id = CAST(:project_id AS uuid)) ORDER BY created_at"
                ),
                {"workspace_id": workspace_id, "project_id": project_id},
            ).mappings().all()
        return [ReviewItem(str(row["id"]), str(row["workspace_id"]), str(row["job_id"]), row["subject_ref"], row["state"], str(row["project_id"]) if row["project_id"] else None, dict(row["detail"] or {})) for row in rows]

    def approve(self, review_item_id: str, actor_id: str) -> ReviewDecision:
        return self._decide(review_item_id, actor_id, "APPROVE", {})

    def reject(self, review_item_id: str, actor_id: str) -> ReviewDecision:
        return self._decide(review_item_id, actor_id, "REJECT", {})

    def edit(self, review_item_id: str, actor_id: str, payload: dict) -> ReviewDecision:
        if not payload:
            raise ValueError("Edit decision requires a structured payload")
        return self._decide(review_item_id, actor_id, "EDIT", payload)

    def _decide(self, review_item_id: str, actor_id: str, decision_name: str, payload: dict) -> ReviewDecision:
        with self._engine.begin() as connection:
            item = connection.execute(
                text(
                    "SELECT id, workspace_id, job_id, subject_ref, state FROM review_items "
                    "WHERE id = :id FOR UPDATE"
                ),
                {"id": review_item_id},
            ).mappings().one_or_none()
            if item is None:
                raise KeyError("Review item not found")
            if item["state"] != "PENDING":
                raise ValueError("Review item already has a decision")
            decision = ReviewDecision(str(uuid4()), str(item["id"]), actor_id, decision_name, payload)
            connection.execute(
                text(
                    "INSERT INTO review_decisions (id, review_item_id, actor_id, decision, payload) "
                    "VALUES (:id, :review_item_id, :actor_id, :decision, CAST(:payload AS jsonb))"
                ),
                {**decision.__dict__, "payload": json.dumps(payload)},
            )
            state = {"APPROVE": "APPROVED", "REJECT": "REJECTED", "EDIT": "EDITED"}[decision_name]
            connection.execute(
                text("UPDATE review_items SET state = :state WHERE id = :id"), {"id": review_item_id, "state": state}
            )
            connection.execute(
                text(
                    "INSERT INTO audit_events (id, actor_id, workspace_id, action, resource_type, resource_id) "
                    "VALUES (:id, :actor_id, :workspace_id, :action, :resource_type, :resource_id)"
                ),
                {
                    "id": str(uuid4()),
                    "actor_id": actor_id,
                    "workspace_id": str(item["workspace_id"]),
                    "action": "review.{0}".format({"APPROVE": "approved", "REJECT": "rejected", "EDIT": "edited"}[decision_name]),
                    "resource_type": "review_item",
                    "resource_id": review_item_id,
                },
            )
        if decision_name in {"APPROVE", "EDIT"}:
            self._workflows.transition(str(item["job_id"]), "RUNNING")
        return decision
