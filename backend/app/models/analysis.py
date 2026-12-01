import json
from dataclasses import dataclass, replace
from datetime import datetime, timezone
from typing import List
from uuid import uuid4
from sqlalchemy import text


@dataclass(frozen=True)
class ConnectionCandidate:
    id: str
    workspace_id: str
    project_id: str
    left_dataset_id: str
    right_dataset_id: str
    result: dict
    created_at: str


@dataclass(frozen=True)
class ToolRun:
    id: str
    workspace_id: str
    job_id: str
    tool_name: str
    tool_version: str
    input_schema_version: str
    arguments: dict
    result_ref: str
    created_at: str


class ToolRunRepository:
    """Records versioned deterministic tool calls without embedding their results."""

    def __init__(self):
        self._items: list[ToolRun] = []

    def record(self, workspace_id: str, job_id: str, runs: list[dict]) -> list[ToolRun]:
        records = []
        for run in runs:
            existing = next(
                (item for item in self._items if item.workspace_id == workspace_id and item.job_id == job_id and item.result_ref == run["result_ref"]),
                None,
            )
            if existing is not None:
                records.append(existing)
                continue
            name, version = run["tool"].rsplit(".v", 1)
            record = ToolRun(
                id=f"trun_{uuid4().hex[:12]}", workspace_id=workspace_id, job_id=job_id,
                tool_name=f"{name}.v{version}", tool_version=version, input_schema_version="1",
                arguments=dict(run["arguments"]), result_ref=run["result_ref"], created_at=datetime.now(timezone.utc).isoformat(),
            )
            self._items.append(record)
            records.append(record)
        return records

    def list_for_job(self, workspace_id: str, job_id: str) -> list[ToolRun]:
        return [item for item in self._items if item.workspace_id == workspace_id and item.job_id == job_id]


class PostgresToolRunRepository:
    """PostgreSQL adapter for immutable, versioned deterministic tool metadata."""

    def __init__(self, engine):
        self.engine = engine

    def record(self, workspace_id: str, job_id: str, runs: list[dict]) -> list[ToolRun]:
        records = []
        with self.engine.begin() as connection:
            for run in runs:
                existing = connection.execute(
                    text(
                        "SELECT id, workspace_id, job_id, tool_name, tool_version, input_schema_version, arguments, result_ref, created_at "
                        "FROM tool_runs WHERE workspace_id = :workspace_id AND job_id = :job_id AND result_ref = :result_ref "
                        "ORDER BY created_at, id LIMIT 1"
                    ),
                    {"workspace_id": workspace_id, "job_id": job_id, "result_ref": run["result_ref"]},
                ).mappings().one_or_none()
                if existing is not None:
                    records.append(ToolRun(
                        str(existing["id"]),
                        str(existing["workspace_id"]),
                        str(existing["job_id"]),
                        existing["tool_name"],
                        existing["tool_version"],
                        existing["input_schema_version"],
                        dict(existing["arguments"]),
                        existing["result_ref"],
                        existing["created_at"].isoformat(),
                    ))
                    continue
                name, version = run["tool"].rsplit(".v", 1)
                row = connection.execute(
                    text(
                        "INSERT INTO tool_runs (id, workspace_id, job_id, tool_name, tool_version, input_schema_version, arguments, result_ref) "
                        "VALUES (:id, :workspace_id, :job_id, :tool_name, :tool_version, :input_schema_version, CAST(:arguments AS jsonb), :result_ref) "
                        "RETURNING id, workspace_id, job_id, tool_name, tool_version, input_schema_version, arguments, result_ref, created_at"
                    ),
                    {"id": str(uuid4()), "workspace_id": workspace_id, "job_id": job_id,
                     "tool_name": f"{name}.v{version}", "tool_version": version, "input_schema_version": "1",
                     "arguments": json.dumps(run["arguments"]), "result_ref": run["result_ref"]},
                ).mappings().one()
                records.append(ToolRun(str(row["id"]), str(row["workspace_id"]), str(row["job_id"]), row["tool_name"], row["tool_version"], row["input_schema_version"], dict(row["arguments"]), row["result_ref"], row["created_at"].isoformat()))
        return records

    def list_for_job(self, workspace_id: str, job_id: str) -> list[ToolRun]:
        with self.engine.connect() as connection:
            rows = connection.execute(
                text(
                    "SELECT id, workspace_id, job_id, tool_name, tool_version, input_schema_version, arguments, result_ref, created_at "
                    "FROM tool_runs WHERE workspace_id = :workspace_id AND job_id = :job_id "
                    "ORDER BY NULLIF(regexp_replace(split_part(result_ref, '/', 4), '-.*$', ''), '')::integer, created_at, id"
                ),
                {"workspace_id": workspace_id, "job_id": job_id},
            ).mappings().all()
        return [ToolRun(str(row["id"]), str(row["workspace_id"]), str(row["job_id"]), row["tool_name"], row["tool_version"], row["input_schema_version"], dict(row["arguments"]), row["result_ref"], row["created_at"].isoformat()) for row in rows]


class PostgresAnalysisJobProjectRepository:
    """Owns the durable project scope for analysis jobs."""

    def __init__(self, engine):
        self.engine = engine

    def link(self, job_id: str, project_id: str) -> None:
        with self.engine.begin() as connection:
            connection.execute(
                text("INSERT INTO analysis_job_projects (analysis_job_id, project_id) VALUES (:job_id, :project_id)"),
                {"job_id": job_id, "project_id": project_id},
            )

    def belongs_to_project(self, job_id: str, project_id: str) -> bool:
        with self.engine.connect() as connection:
            return connection.execute(
                text("SELECT 1 FROM analysis_job_projects WHERE analysis_job_id = :job_id AND project_id = :project_id"),
                {"job_id": job_id, "project_id": project_id},
            ).scalar_one_or_none() is not None

    def project_id_for_job(self, job_id: str) -> str:
        with self.engine.connect() as connection:
            project_id = connection.execute(
                text("SELECT project_id FROM analysis_job_projects WHERE analysis_job_id = :job_id"),
                {"job_id": job_id},
            ).scalar_one_or_none()
        if project_id is None:
            raise KeyError("Job project scope not found")
        return str(project_id)


@dataclass(frozen=True)
class ProjectInsight:
    id: str
    workspace_id: str
    project_id: str
    dataset_id: str
    result: dict
    created_at: str


class ConnectionRepository:
    """Stores deterministic, project-scoped technical connection evidence."""

    def __init__(self):
        self._items: list[ConnectionCandidate] = []

    def create(self, workspace_id: str, project_id: str, left_dataset_id: str, right_dataset_id: str, result: dict) -> ConnectionCandidate:
        candidate = ConnectionCandidate(
            id=f"con_{uuid4().hex[:12]}", workspace_id=workspace_id, project_id=project_id,
            left_dataset_id=left_dataset_id, right_dataset_id=right_dataset_id, result=dict(result),
            created_at=datetime.now(timezone.utc).isoformat(),
        )
        self._items.append(candidate)
        return candidate

    def list_for_project(self, workspace_id: str, project_id: str) -> list[ConnectionCandidate]:
        return [item for item in reversed(self._items) if item.workspace_id == workspace_id and item.project_id == project_id]

    def set_review_state(self, workspace_id: str, project_id: str, candidate_id: str, review_state: str) -> ConnectionCandidate:
        for index, item in enumerate(self._items):
            if item.id == candidate_id and item.workspace_id == workspace_id and item.project_id == project_id:
                updated = replace(item, result={**item.result, "review_state": review_state})
                self._items[index] = updated
                return updated
        raise KeyError("Connection candidate not found")


class PostgresConnectionRepository:
    """PostgreSQL adapter for durable connection evidence records."""

    def __init__(self, engine):
        self.engine = engine

    def create(self, workspace_id: str, project_id: str, left_dataset_id: str, right_dataset_id: str, result: dict) -> ConnectionCandidate:
        with self.engine.begin() as connection:
            row = connection.execute(
                text(
                    "INSERT INTO connection_candidates (id, workspace_id, project_id, left_dataset_id, right_dataset_id, result) "
                    "VALUES (:id, :workspace_id, :project_id, :left_dataset_id, :right_dataset_id, CAST(:result AS jsonb)) "
                    "RETURNING id, workspace_id, project_id, left_dataset_id, right_dataset_id, result, created_at"
                ),
                {"id": str(uuid4()), "workspace_id": workspace_id, "project_id": project_id,
                 "left_dataset_id": left_dataset_id, "right_dataset_id": right_dataset_id, "result": json.dumps(result)},
            ).mappings().one()
        return self._from_row(row)

    def list_for_project(self, workspace_id: str, project_id: str) -> list[ConnectionCandidate]:
        with self.engine.connect() as connection:
            rows = connection.execute(
                text(
                    "SELECT id, workspace_id, project_id, left_dataset_id, right_dataset_id, result, created_at "
                    "FROM connection_candidates WHERE workspace_id = :workspace_id AND project_id = :project_id ORDER BY created_at DESC"
                ),
                {"workspace_id": workspace_id, "project_id": project_id},
            ).mappings().all()
        return [self._from_row(row) for row in rows]

    def set_review_state(self, workspace_id: str, project_id: str, candidate_id: str, review_state: str) -> ConnectionCandidate:
        with self.engine.begin() as connection:
            row = connection.execute(
                text(
                    "UPDATE connection_candidates SET result = result || CAST(:review_state AS jsonb) "
                    "WHERE id = :id AND workspace_id = :workspace_id AND project_id = :project_id "
                    "RETURNING id, workspace_id, project_id, left_dataset_id, right_dataset_id, result, created_at"
                ),
                {"id": candidate_id, "workspace_id": workspace_id, "project_id": project_id,
                 "review_state": json.dumps({"review_state": review_state})},
            ).mappings().one_or_none()
        if row is None:
            raise KeyError("Connection candidate not found")
        return self._from_row(row)

    @staticmethod
    def _from_row(row) -> ConnectionCandidate:
        return ConnectionCandidate(
            id=str(row["id"]), workspace_id=str(row["workspace_id"]), project_id=str(row["project_id"]),
            left_dataset_id=str(row["left_dataset_id"]), right_dataset_id=str(row["right_dataset_id"]),
            result=dict(row["result"]), created_at=row["created_at"].isoformat(),
        )


class ProjectInsightRepository:
    """Keeps only verified insights together with their inspectable evidence payload."""

    def __init__(self):
        self._items: list[ProjectInsight] = []

    def publish(self, workspace_id: str, project_id: str, dataset_id: str, result: dict) -> ProjectInsight:
        if result.get("status") != "VERIFIED" or not result.get("evidence"):
            raise ValueError("Only verified insights with evidence can be published")
        insight = ProjectInsight(
            id=f"ins_{uuid4().hex[:12]}", workspace_id=workspace_id, project_id=project_id,
            dataset_id=dataset_id, result=dict(result), created_at=datetime.now(timezone.utc).isoformat(),
        )
        self._items.append(insight)
        return insight

    def list_for_project(self, workspace_id: str, project_id: str) -> list[ProjectInsight]:
        return [item for item in reversed(self._items) if item.workspace_id == workspace_id and item.project_id == project_id]


class PostgresProjectInsightRepository:
    """Persists the evidence package before making its associated insight visible."""

    def __init__(self, engine):
        self.engine = engine

    def publish(self, workspace_id: str, project_id: str, dataset_id: str, result: dict) -> ProjectInsight:
        if result.get("status") != "VERIFIED" or not result.get("evidence"):
            raise ValueError("Only verified insights with evidence can be published")
        evidence_id = str(uuid4())
        insight_id = str(uuid4())
        with self.engine.begin() as connection:
            connection.execute(
                text(
                    "INSERT INTO evidence_packages (id, workspace_id, project_id, payload) "
                    "VALUES (:id, :workspace_id, :project_id, CAST(:payload AS jsonb))"
                ),
                {"id": evidence_id, "workspace_id": workspace_id, "project_id": project_id, "payload": json.dumps(result)},
            )
            row = connection.execute(
                text(
                    "INSERT INTO insights (id, workspace_id, project_id, dataset_id, evidence_package_id, title, body) "
                    "VALUES (:id, :workspace_id, :project_id, :dataset_id, :evidence_package_id, :title, :body) "
                    "RETURNING id, workspace_id, project_id, dataset_id, evidence_package_id, created_at"
                ),
                {"id": insight_id, "workspace_id": workspace_id, "project_id": project_id, "dataset_id": dataset_id,
                 "evidence_package_id": evidence_id, "title": result["title"], "body": result["summary"]},
            ).mappings().one()
        return ProjectInsight(str(row["id"]), str(row["workspace_id"]), str(row["project_id"]), dataset_id, dict(result), row["created_at"].isoformat())

    def list_for_project(self, workspace_id: str, project_id: str) -> list[ProjectInsight]:
        with self.engine.connect() as connection:
            rows = connection.execute(
                text(
                    "SELECT i.id, i.workspace_id, i.project_id, i.dataset_id, ep.payload, i.created_at "
                    "FROM insights i JOIN evidence_packages ep ON ep.id = i.evidence_package_id "
                    "WHERE i.workspace_id = :workspace_id AND i.project_id = :project_id ORDER BY i.created_at DESC"
                ),
                {"workspace_id": workspace_id, "project_id": project_id},
            ).mappings().all()
        return [
            ProjectInsight(str(row["id"]), str(row["workspace_id"]), str(row["project_id"]), str(row["dataset_id"]) if row["dataset_id"] else "", dict(row["payload"]), row["created_at"].isoformat())
            for row in rows
        ]


@dataclass(frozen=True)
class Insight:
    id: str
    workspace_id: str
    title: str
    evidence_refs: List[str]
    created_at: str


class InsightRepository:
    """Prevents publication of claims that cannot be traced to evidence."""

    def __init__(self):
        self._insights: List[Insight] = []

    def publish(self, workspace_id: str, title: str, evidence_refs: List[str]) -> Insight:
        if not evidence_refs:
            raise ValueError("An insight requires at least one evidence reference")
        insight = Insight(
            id=f"ins_{uuid4().hex[:12]}",
            workspace_id=workspace_id,
            title=title,
            evidence_refs=list(evidence_refs),
            created_at=datetime.now(timezone.utc).isoformat(),
        )
        self._insights.append(insight)
        return insight
