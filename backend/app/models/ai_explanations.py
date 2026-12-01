"""Durable, project-scoped records for evidence-only AI explanation attempts."""
from dataclasses import dataclass
from datetime import datetime, timezone
import json
from typing import Optional
from uuid import uuid4

from sqlalchemy import text


@dataclass(frozen=True)
class NewAIExplanation:
    workspace_id: str
    project_id: str
    insight_id: str
    provider: str
    model: str
    prompt_version: str
    evidence_hash: str
    state: str
    content: Optional[dict] = None
    error_code: Optional[str] = None
    question: Optional[str] = None


@dataclass(frozen=True)
class AIExplanation:
    id: str
    workspace_id: str
    project_id: str
    insight_id: str
    provider: str
    model: str
    prompt_version: str
    evidence_hash: str
    state: str
    content: Optional[dict]
    error_code: Optional[str]
    question: Optional[str]
    requested_at: str
    completed_at: Optional[str]


class AIExplanationRepository:
    def __init__(self):
        self._items: list[AIExplanation] = []

    def create(self, item: NewAIExplanation) -> AIExplanation:
        now = datetime.now(timezone.utc).isoformat()
        record = AIExplanation(
            id=f"aiexp_{uuid4().hex[:12]}",
            workspace_id=item.workspace_id,
            project_id=item.project_id,
            insight_id=item.insight_id,
            provider=item.provider,
            model=item.model,
            prompt_version=item.prompt_version,
            evidence_hash=item.evidence_hash,
            state=item.state,
            content=dict(item.content) if item.content else None,
            error_code=item.error_code,
            question=item.question,
            requested_at=now,
            completed_at=now if item.state in {"completed", "rejected", "unavailable"} else None,
        )
        self._items.append(record)
        return record

    def get_for_project(self, workspace_id: str, project_id: str, explanation_id: str) -> Optional[AIExplanation]:
        return next((item for item in self._items if item.id == explanation_id and item.workspace_id == workspace_id and item.project_id == project_id), None)

    def list_for_insight(self, workspace_id: str, project_id: str, insight_id: str) -> list[AIExplanation]:
        return [item for item in reversed(self._items) if item.workspace_id == workspace_id and item.project_id == project_id and item.insight_id == insight_id]


class PostgresAIExplanationRepository:
    def __init__(self, engine):
        self.engine = engine

    def create(self, item: NewAIExplanation) -> AIExplanation:
        completed = item.state in {"completed", "rejected", "unavailable"}
        with self.engine.begin() as connection:
            row = connection.execute(
                text(
                    "INSERT INTO ai_explanations (id, workspace_id, project_id, insight_id, provider, model, prompt_version, evidence_hash, state, content, error_code, question, completed_at) "
                    "VALUES (:id, :workspace_id, :project_id, :insight_id, :provider, :model, :prompt_version, :evidence_hash, :state, CAST(:content AS jsonb), :error_code, :question, "
                    "CASE WHEN :completed THEN now() ELSE NULL END) "
                    "RETURNING id, workspace_id, project_id, insight_id, provider, model, prompt_version, evidence_hash, state, content, error_code, question, requested_at, completed_at"
                ),
                {"id": str(uuid4()), "workspace_id": item.workspace_id, "project_id": item.project_id, "insight_id": item.insight_id,
                 "provider": item.provider, "model": item.model, "prompt_version": item.prompt_version, "evidence_hash": item.evidence_hash,
                 "state": item.state, "content": json.dumps(item.content) if item.content is not None else None, "error_code": item.error_code, "question": item.question, "completed": completed},
            ).mappings().one()
        return self._from_row(row)

    def get_for_project(self, workspace_id: str, project_id: str, explanation_id: str) -> Optional[AIExplanation]:
        with self.engine.connect() as connection:
            row = connection.execute(
                text("SELECT id, workspace_id, project_id, insight_id, provider, model, prompt_version, evidence_hash, state, content, error_code, question, requested_at, completed_at FROM ai_explanations WHERE id = :id AND workspace_id = :workspace_id AND project_id = :project_id"),
                {"id": explanation_id, "workspace_id": workspace_id, "project_id": project_id},
            ).mappings().one_or_none()
        return self._from_row(row) if row is not None else None

    def list_for_insight(self, workspace_id: str, project_id: str, insight_id: str) -> list[AIExplanation]:
        with self.engine.connect() as connection:
            rows = connection.execute(
                text("SELECT id, workspace_id, project_id, insight_id, provider, model, prompt_version, evidence_hash, state, content, error_code, question, requested_at, completed_at FROM ai_explanations WHERE workspace_id = :workspace_id AND project_id = :project_id AND insight_id = :insight_id ORDER BY requested_at DESC"),
                {"workspace_id": workspace_id, "project_id": project_id, "insight_id": insight_id},
            ).mappings().all()
        return [self._from_row(row) for row in rows]

    @staticmethod
    def _from_row(row) -> AIExplanation:
        return AIExplanation(
            id=str(row["id"]), workspace_id=str(row["workspace_id"]), project_id=str(row["project_id"]), insight_id=str(row["insight_id"]),
            provider=row["provider"], model=row["model"], prompt_version=row["prompt_version"], evidence_hash=row["evidence_hash"],
            state=row["state"], content=dict(row["content"]) if row["content"] is not None else None, error_code=row["error_code"], question=row["question"],
            requested_at=row["requested_at"].isoformat(), completed_at=row["completed_at"].isoformat() if row["completed_at"] else None,
        )
