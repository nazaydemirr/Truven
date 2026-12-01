from dataclasses import dataclass, replace
from datetime import datetime, timedelta, timezone
import json
from typing import Dict, List, Optional
from uuid import uuid4
from sqlalchemy import text

from app.core.workflows import ALLOWED_TRANSITIONS, JobState


@dataclass(frozen=True)
class WorkflowJob:
    id: str
    workspace_id: str
    dataset_version_ids: List[str]
    state: str
    checkpoint_ref: Optional[str]
    failure_code: Optional[str] = None
    current_step: str = "import"
    created_at: Optional[str] = None
    parent_job_id: Optional[str] = None
    job_group_id: Optional[str] = None


class WorkflowRepository:
    """Persistent-store contract for allowed job transitions and review checkpoints."""

    def __init__(self):
        self._jobs: Dict[str, WorkflowJob] = {}
        self._retry_counts: Dict[str, int] = {}
        self._cancel_requested: set[str] = set()
        self._leases: Dict[str, tuple[str, datetime]] = {}

    def create_job(self, workspace_id: str, dataset_version_ids: List[str], current_step: str = "import", parent_job_id: Optional[str] = None, job_group_id: Optional[str] = None) -> WorkflowJob:
        job_id = f"job_{uuid4().hex[:12]}"
        job = WorkflowJob(
            id=job_id,
            workspace_id=workspace_id,
            dataset_version_ids=list(dataset_version_ids),
            state=JobState.QUEUED.value,
            checkpoint_ref=None,
            current_step=current_step,
            created_at=datetime.now(timezone.utc).isoformat(),
            parent_job_id=parent_job_id,
            job_group_id=job_group_id or parent_job_id or job_id,
        )
        self._jobs[job.id] = job
        self._retry_counts[job.id] = 0
        return job

    def save_checkpoint(self, job_id: str, checkpoint_ref: str) -> WorkflowJob:
        job = self._get(job_id)
        updated = replace(job, checkpoint_ref=checkpoint_ref)
        self._jobs[job_id] = updated
        return updated

    def update_step(self, job_id: str, current_step: str) -> WorkflowJob:
        job = self._get(job_id)
        updated = replace(job, current_step=current_step)
        self._jobs[job_id] = updated
        return updated

    def transition(self, job_id: str, next_state: str) -> WorkflowJob:
        job = self._get(job_id)
        current = JobState(job.state)
        target = JobState(next_state)
        if current == JobState.RUNNING and job_id in self._cancel_requested:
            target = JobState.CANCELLED
        if target not in ALLOWED_TRANSITIONS[current]:
            raise ValueError("Invalid workflow transition: {0} -> {1}".format(current.value, target.value))
        updated = replace(job, state=target.value)
        self._jobs[job_id] = updated
        if target == JobState.CANCELLED:
            self._cancel_requested.discard(job_id)
        if target != JobState.RUNNING:
            self._leases.pop(job_id, None)
        return updated

    def fail(self, job_id: str, failure_code: str) -> WorkflowJob:
        failed = self.transition(job_id, JobState.FAILED.value)
        if failed.state == JobState.CANCELLED.value:
            return failed
        updated = replace(failed, failure_code=failure_code)
        self._jobs[job_id] = updated
        return updated

    def list_queued(self, current_step: Optional[str] = None) -> List[WorkflowJob]:
        return [
            job
            for job in self._jobs.values()
            if job.state == JobState.QUEUED.value and (current_step is None or job.current_step == current_step)
        ]

    def list_all(self) -> List[WorkflowJob]:
        return list(self._jobs.values())

    def get(self, job_id: str) -> WorkflowJob:
        return self._get(job_id)

    def request_cancel(self, job_id: str) -> None:
        self._get(job_id)
        self._cancel_requested.add(job_id)

    def is_cancel_requested(self, job_id: str) -> bool:
        self._get(job_id)
        return job_id in self._cancel_requested

    def claim(self, job_id: str, lease_owner: str, lease_seconds: float) -> Optional[WorkflowJob]:
        job = self._get(job_id)
        if job.state != JobState.QUEUED.value:
            return None
        active = self.transition(job_id, JobState.RUNNING.value)
        self._leases[job_id] = (lease_owner, datetime.now(timezone.utc) + timedelta(seconds=lease_seconds))
        return active

    def renew_lease(self, job_id: str, lease_owner: str, lease_seconds: float) -> bool:
        job = self._get(job_id)
        lease = self._leases.get(job_id)
        if job.state != JobState.RUNNING.value or lease is None or lease[0] != lease_owner:
            return False
        self._leases[job_id] = (lease_owner, datetime.now(timezone.utc) + timedelta(seconds=lease_seconds))
        return True

    def recover_stale_running(self, now: Optional[datetime] = None, current_step: Optional[str] = None) -> List[WorkflowJob]:
        recovered = []
        current_time = now or datetime.now(timezone.utc)
        for job_id, job in list(self._jobs.items()):
            if job.state != JobState.RUNNING.value or (current_step is not None and job.current_step != current_step):
                continue
            lease = self._leases.get(job_id)
            if lease is not None and lease[1] > current_time:
                continue
            target = JobState.CANCELLED if job_id in self._cancel_requested else JobState.QUEUED
            updated = replace(job, state=target.value)
            self._jobs[job_id] = updated
            self._leases.pop(job_id, None)
            if target == JobState.CANCELLED:
                self._cancel_requested.discard(job_id)
            else:
                recovered.append(updated)
        return recovered

    def increment_retry(self, job_id: str) -> int:
        self._get(job_id)
        self._retry_counts[job_id] += 1
        return self._retry_counts[job_id]

    def decrement_retry(self, job_id: str) -> int:
        self._get(job_id)
        self._retry_counts[job_id] = max(0, self._retry_counts[job_id] - 1)
        return self._retry_counts[job_id]

    def retry_count(self, job_id: str) -> int:
        self._get(job_id)
        return self._retry_counts[job_id]

    def _get(self, job_id: str) -> WorkflowJob:
        if job_id not in self._jobs:
            raise KeyError("Job not found")
        return self._jobs[job_id]


class PostgresWorkflowRepository:
    """Transactional PostgreSQL adapter for durable workflow state and checkpoints."""

    def __init__(self, engine):
        self.engine = engine

    def create_job(self, workspace_id: str, dataset_version_ids: List[str], idempotency_key: Optional[str] = None, current_step: str = "import", parent_job_id: Optional[str] = None, job_group_id: Optional[str] = None) -> WorkflowJob:
        job_id = str(uuid4())
        values = {
            "id": job_id,
            "workspace_id": workspace_id,
            "dataset_version_ids": json.dumps(dataset_version_ids),
            "current_step": current_step,
            "state": JobState.QUEUED.value,
            "idempotency_key": idempotency_key or "job-{0}".format(uuid4().hex),
            "parent_job_id": parent_job_id,
            "job_group_id": job_group_id or parent_job_id or job_id,
        }
        with self.engine.begin() as connection:
            row = connection.execute(
                text(
                    "INSERT INTO analysis_jobs "
                    "(id, workspace_id, dataset_version_ids, current_step, state, idempotency_key, parent_job_id, job_group_id) "
                    "VALUES (:id, :workspace_id, CAST(:dataset_version_ids AS jsonb), :current_step, :state, :idempotency_key, CAST(:parent_job_id AS uuid), CAST(:job_group_id AS uuid)) "
                    "ON CONFLICT (workspace_id, idempotency_key) DO UPDATE "
                    "SET idempotency_key = EXCLUDED.idempotency_key "
                    "RETURNING id, workspace_id, dataset_version_ids, current_step, state, checkpoint_ref, failure_code, created_at, parent_job_id, job_group_id"
                ),
                values,
            ).mappings().one()
        return self._to_job(row)

    def latest_for_dataset_version(self, workspace_id: str, dataset_version_id: str) -> Optional[WorkflowJob]:
        with self.engine.connect() as connection:
            row = connection.execute(
                text(
                    "SELECT id, workspace_id, dataset_version_ids, current_step, state, checkpoint_ref, failure_code, created_at, parent_job_id, job_group_id "
                    "FROM analysis_jobs WHERE workspace_id = :workspace_id "
                    "AND dataset_version_ids @> CAST(:dataset_version_ids AS jsonb) "
                    "ORDER BY created_at DESC LIMIT 1"
                ),
                {"workspace_id": workspace_id, "dataset_version_ids": json.dumps([dataset_version_id])},
            ).mappings().one_or_none()
        return self._to_job(row) if row is not None else None

    def save_checkpoint(self, job_id: str, checkpoint_ref: str) -> WorkflowJob:
        with self.engine.begin() as connection:
            row = connection.execute(
                text(
                    "UPDATE analysis_jobs SET checkpoint_ref = :checkpoint_ref "
                    "WHERE id = :job_id "
                    "RETURNING id, workspace_id, dataset_version_ids, current_step, state, checkpoint_ref, failure_code, created_at, parent_job_id, job_group_id"
                ),
                {"job_id": job_id, "checkpoint_ref": checkpoint_ref},
            ).mappings().one_or_none()
            if row is None:
                raise KeyError("Job not found")
            connection.execute(
                text(
                    "INSERT INTO workflow_checkpoints (id, job_id, step_name, payload_ref) "
                    "VALUES (:id, :job_id, :step_name, :payload_ref)"
                ),
                {"id": str(uuid4()), "job_id": job_id, "step_name": "checkpoint", "payload_ref": checkpoint_ref},
            )
        return self._to_job(row)

    def update_step(self, job_id: str, current_step: str) -> WorkflowJob:
        with self.engine.begin() as connection:
            row = connection.execute(
                text(
                    "UPDATE analysis_jobs SET current_step = :current_step "
                    "WHERE id = :job_id "
                    "RETURNING id, workspace_id, dataset_version_ids, current_step, state, checkpoint_ref, failure_code, created_at, parent_job_id, job_group_id"
                ),
                {"job_id": job_id, "current_step": current_step},
            ).mappings().one_or_none()
            if row is None:
                raise KeyError("Job not found")
            connection.execute(
                text(
                    "INSERT INTO workflow_checkpoints (id, job_id, step_name, payload_ref) "
                    "VALUES (:id, :job_id, :step_name, :payload_ref)"
                ),
                {"id": str(uuid4()), "job_id": job_id, "step_name": current_step, "payload_ref": "step://{0}".format(current_step)},
            )
        return self._to_job(row)

    def transition(self, job_id: str, next_state: str) -> WorkflowJob:
        target = JobState(next_state)
        with self.engine.begin() as connection:
            current_row = connection.execute(
                text("SELECT state, cancel_requested FROM analysis_jobs WHERE id = :job_id FOR UPDATE"), {"job_id": job_id}
            ).mappings().one_or_none()
            if current_row is None:
                raise KeyError("Job not found")
            current = JobState(current_row["state"])
            if current == JobState.RUNNING and current_row["cancel_requested"]:
                target = JobState.CANCELLED
            if target not in ALLOWED_TRANSITIONS[current]:
                raise ValueError("Invalid workflow transition: {0} -> {1}".format(current.value, target.value))
            row = connection.execute(
                text(
                    "UPDATE analysis_jobs SET state = :state, failure_code = CASE WHEN :state = 'FAILED' THEN failure_code ELSE NULL END, "
                    "lease_owner = CASE WHEN :state = 'RUNNING' THEN lease_owner ELSE NULL END, "
                    "lease_expires_at = CASE WHEN :state = 'RUNNING' THEN lease_expires_at ELSE NULL END WHERE id = :job_id "
                    "RETURNING id, workspace_id, dataset_version_ids, current_step, state, checkpoint_ref, failure_code, created_at, parent_job_id, job_group_id"
                ),
                {"job_id": job_id, "state": target.value},
            ).mappings().one()
            connection.execute(
                text(
                    "INSERT INTO job_events (id, job_id, previous_state, next_state) "
                    "VALUES (:id, :job_id, :previous_state, :next_state)"
                ),
                {"id": str(uuid4()), "job_id": job_id, "previous_state": current.value, "next_state": target.value},
            )
        return self._to_job(row)

    def fail(self, job_id: str, failure_code: str) -> WorkflowJob:
        if self.is_cancel_requested(job_id):
            return self.transition(job_id, JobState.CANCELLED.value)
        with self.engine.begin() as connection:
            current_row = connection.execute(
                text("SELECT state FROM analysis_jobs WHERE id = :job_id FOR UPDATE"), {"job_id": job_id}
            ).mappings().one_or_none()
            if current_row is None:
                raise KeyError("Job not found")
            current = JobState(current_row["state"])
            if JobState.FAILED not in ALLOWED_TRANSITIONS[current]:
                raise ValueError("Invalid workflow transition: {0} -> FAILED".format(current.value))
            row = connection.execute(
                text(
                    "UPDATE analysis_jobs SET state = 'FAILED', failure_code = :failure_code, lease_owner = NULL, lease_expires_at = NULL WHERE id = :job_id "
                    "RETURNING id, workspace_id, dataset_version_ids, current_step, state, checkpoint_ref, failure_code, created_at, parent_job_id, job_group_id"
                ),
                {"job_id": job_id, "failure_code": failure_code},
            ).mappings().one()
            connection.execute(
                text(
                    "INSERT INTO job_events (id, job_id, previous_state, next_state) "
                    "VALUES (:id, :job_id, :previous_state, 'FAILED')"
                ),
                {"id": str(uuid4()), "job_id": job_id, "previous_state": current.value},
            )
        return self._to_job(row)

    def list_queued(self, current_step: Optional[str] = None) -> List[WorkflowJob]:
        step_filter = " AND current_step = :current_step" if current_step is not None else ""
        values = {"state": JobState.QUEUED.value}
        if current_step is not None:
            values["current_step"] = current_step
        with self.engine.connect() as connection:
            rows = connection.execute(
                text(
                    "SELECT id, workspace_id, dataset_version_ids, current_step, state, checkpoint_ref, failure_code, created_at, parent_job_id, job_group_id "
                    "FROM analysis_jobs WHERE state = :state" + step_filter + " ORDER BY created_at"
                ),
                values,
            ).mappings().all()
        return [self._to_job(row) for row in rows]

    def list_for_project(self, workspace_id: str, project_id: str, limit: int = 12) -> List[WorkflowJob]:
        with self.engine.connect() as connection:
            rows = connection.execute(
                text(
                    "SELECT DISTINCT aj.id, aj.workspace_id, aj.dataset_version_ids, aj.current_step, "
                    "aj.state, aj.checkpoint_ref, aj.failure_code, aj.created_at, aj.parent_job_id, aj.job_group_id, "
                    "CASE aj.state "
                    "WHEN :running_state THEN 0 WHEN :queued_state THEN 1 "
                    "WHEN :review_state THEN 2 WHEN :paused_state THEN 3 WHEN :failed_state THEN 4 "
                    "ELSE 5 END AS visibility_priority "
                    "FROM analysis_jobs aj "
                    "LEFT JOIN analysis_job_projects ajp ON ajp.analysis_job_id = aj.id "
                    "LEFT JOIN LATERAL jsonb_array_elements_text(aj.dataset_version_ids) dsv(version_id) ON true "
                    "LEFT JOIN dataset_versions dv ON dv.id::text = dsv.version_id "
                    "LEFT JOIN datasets d ON d.id = dv.dataset_id "
                    "WHERE aj.workspace_id = :workspace_id "
                    "AND (ajp.project_id = CAST(:project_id AS uuid) OR d.project_id = CAST(:project_id AS uuid)) "
                    "ORDER BY visibility_priority, aj.created_at DESC LIMIT :limit"
                ),
                {
                    "workspace_id": workspace_id,
                    "project_id": project_id,
                    "limit": limit,
                    "running_state": JobState.RUNNING.value,
                    "queued_state": JobState.QUEUED.value,
                    "review_state": JobState.WAITING_FOR_REVIEW.value,
                    "paused_state": JobState.PAUSED.value,
                    "failed_state": JobState.FAILED.value,
                },
            ).mappings().all()
        return [self._to_job(row) for row in rows]

    def latest_linked_for_project_step(self, workspace_id: str, project_id: str, current_step: str, state: str) -> Optional[WorkflowJob]:
        jobs = self.list_linked_for_project_step(workspace_id, project_id, current_step, state, limit=1)
        return jobs[0] if jobs else None

    def list_linked_for_project_step(self, workspace_id: str, project_id: str, current_step: str, state: str, limit: int = 8) -> List[WorkflowJob]:
        with self.engine.connect() as connection:
            rows = connection.execute(
                text(
                    "SELECT aj.id, aj.workspace_id, aj.dataset_version_ids, aj.current_step, "
                    "aj.state, aj.checkpoint_ref, aj.failure_code, aj.created_at, aj.parent_job_id, aj.job_group_id "
                    "FROM analysis_jobs aj "
                    "JOIN analysis_job_projects ajp ON ajp.analysis_job_id = aj.id "
                    "WHERE aj.workspace_id = :workspace_id "
                    "AND ajp.project_id = CAST(:project_id AS uuid) "
                    "AND aj.current_step = :current_step AND aj.state = :state "
                    "ORDER BY aj.created_at DESC, aj.id DESC LIMIT :limit"
                ),
                {
                    "workspace_id": workspace_id,
                    "project_id": project_id,
                    "current_step": current_step,
                    "state": state,
                    "limit": max(1, min(limit, 20)),
                },
            ).mappings().all()
        return [self._to_job(row) for row in rows]

    def get_for_project(self, workspace_id: str, project_id: str, job_id: str) -> WorkflowJob:
        with self.engine.connect() as connection:
            row = connection.execute(
                text(
                    "SELECT DISTINCT aj.id, aj.workspace_id, aj.dataset_version_ids, aj.current_step, "
                    "aj.state, aj.checkpoint_ref, aj.failure_code, aj.created_at, aj.parent_job_id, aj.job_group_id "
                    "FROM analysis_jobs aj "
                    "LEFT JOIN analysis_job_projects ajp ON ajp.analysis_job_id = aj.id "
                    "LEFT JOIN LATERAL jsonb_array_elements_text(aj.dataset_version_ids) dsv(version_id) ON true "
                    "LEFT JOIN dataset_versions dv ON dv.id::text = dsv.version_id "
                    "LEFT JOIN datasets d ON d.id = dv.dataset_id "
                    "WHERE aj.id = CAST(:job_id AS uuid) AND aj.workspace_id = :workspace_id "
                    "AND (ajp.project_id = CAST(:project_id AS uuid) OR d.project_id = CAST(:project_id AS uuid))"
                ),
                {"job_id": job_id, "workspace_id": workspace_id, "project_id": project_id},
            ).mappings().one_or_none()
        if row is None:
            raise KeyError("Job not found in selected project")
        return self._to_job(row)

    def list_active_for_project(self, workspace_id: str, project_id: str) -> List[WorkflowJob]:
        with self.engine.connect() as connection:
            rows = connection.execute(
                text(
                    "SELECT DISTINCT aj.id, aj.workspace_id, aj.dataset_version_ids, aj.current_step, "
                    "aj.state, aj.checkpoint_ref, aj.failure_code, aj.created_at, aj.parent_job_id, aj.job_group_id "
                    "FROM analysis_jobs aj "
                    "LEFT JOIN analysis_job_projects ajp ON ajp.analysis_job_id = aj.id "
                    "LEFT JOIN LATERAL jsonb_array_elements_text(aj.dataset_version_ids) dsv(version_id) ON true "
                    "LEFT JOIN dataset_versions dv ON dv.id::text = dsv.version_id "
                    "LEFT JOIN datasets d ON d.id = dv.dataset_id "
                    "WHERE aj.workspace_id = :workspace_id "
                    "AND (ajp.project_id = CAST(:project_id AS uuid) OR d.project_id = CAST(:project_id AS uuid)) "
                    "AND aj.state IN (:queued_state, :running_state) "
                    "ORDER BY aj.created_at"
                ),
                {
                    "workspace_id": workspace_id,
                    "project_id": project_id,
                    "queued_state": JobState.QUEUED.value,
                    "running_state": JobState.RUNNING.value,
                },
            ).mappings().all()
        return [self._to_job(row) for row in rows]

    def list_open_for_project(self, workspace_id: str, project_id: str) -> List[WorkflowJob]:
        with self.engine.connect() as connection:
            rows = connection.execute(
                text(
                    "SELECT DISTINCT aj.id, aj.workspace_id, aj.dataset_version_ids, aj.current_step, "
                    "aj.state, aj.checkpoint_ref, aj.failure_code, aj.created_at, aj.parent_job_id, aj.job_group_id "
                    "FROM analysis_jobs aj "
                    "LEFT JOIN analysis_job_projects ajp ON ajp.analysis_job_id = aj.id "
                    "LEFT JOIN LATERAL jsonb_array_elements_text(aj.dataset_version_ids) dsv(version_id) ON true "
                    "LEFT JOIN dataset_versions dv ON dv.id::text = dsv.version_id "
                    "LEFT JOIN datasets d ON d.id = dv.dataset_id "
                    "WHERE aj.workspace_id = :workspace_id "
                    "AND (ajp.project_id = CAST(:project_id AS uuid) OR d.project_id = CAST(:project_id AS uuid)) "
                    "AND aj.state IN (:queued_state, :running_state, :review_state, :paused_state) "
                    "ORDER BY aj.created_at"
                ),
                {
                    "workspace_id": workspace_id,
                    "project_id": project_id,
                    "queued_state": JobState.QUEUED.value,
                    "running_state": JobState.RUNNING.value,
                    "review_state": JobState.WAITING_FOR_REVIEW.value,
                    "paused_state": JobState.PAUSED.value,
                },
            ).mappings().all()
        return [self._to_job(row) for row in rows]

    def get(self, job_id: str) -> WorkflowJob:
        with self.engine.connect() as connection:
            row = connection.execute(
                text("SELECT id, workspace_id, dataset_version_ids, current_step, state, checkpoint_ref, failure_code, created_at, parent_job_id, job_group_id FROM analysis_jobs WHERE id = :id"),
                {"id": job_id},
            ).mappings().one_or_none()
        if row is None:
            raise KeyError("Job not found")
        return self._to_job(row)

    def request_cancel(self, job_id: str) -> None:
        with self.engine.begin() as connection:
            updated = connection.execute(
                text("UPDATE analysis_jobs SET cancel_requested = true WHERE id = :id"), {"id": job_id}
            ).rowcount
        if not updated:
            raise KeyError("Job not found")

    def is_cancel_requested(self, job_id: str) -> bool:
        with self.engine.connect() as connection:
            value = connection.execute(
                text("SELECT cancel_requested FROM analysis_jobs WHERE id = :id"), {"id": job_id}
            ).scalar_one_or_none()
        if value is None:
            raise KeyError("Job not found")
        return bool(value)

    def claim(self, job_id: str, lease_owner: str, lease_seconds: float) -> Optional[WorkflowJob]:
        with self.engine.begin() as connection:
            row = connection.execute(
                text(
                    "UPDATE analysis_jobs SET state = 'RUNNING', lease_owner = :lease_owner, "
                    "lease_expires_at = now() + (:lease_seconds * interval '1 second') "
                    "WHERE id = :job_id AND state = 'QUEUED' "
                    "RETURNING id, workspace_id, dataset_version_ids, current_step, state, checkpoint_ref, failure_code, created_at, parent_job_id, job_group_id"
                ),
                {"job_id": job_id, "lease_owner": lease_owner, "lease_seconds": lease_seconds},
            ).mappings().one_or_none()
            if row is not None:
                connection.execute(
                    text("INSERT INTO job_events (id, job_id, previous_state, next_state) VALUES (:id, :job_id, 'QUEUED', 'RUNNING')"),
                    {"id": str(uuid4()), "job_id": job_id},
                )
        return self._to_job(row) if row is not None else None

    def renew_lease(self, job_id: str, lease_owner: str, lease_seconds: float) -> bool:
        with self.engine.begin() as connection:
            updated = connection.execute(
                text(
                    "UPDATE analysis_jobs SET lease_expires_at = now() + (:lease_seconds * interval '1 second') "
                    "WHERE id = :job_id AND state = 'RUNNING' AND lease_owner = :lease_owner"
                ),
                {"job_id": job_id, "lease_owner": lease_owner, "lease_seconds": lease_seconds},
            ).rowcount
        return bool(updated)

    def recover_stale_running(self, current_step: Optional[str] = None) -> List[WorkflowJob]:
        recovered = []
        step_filter = " AND current_step = :current_step" if current_step is not None else ""
        values = {"current_step": current_step} if current_step is not None else {}
        with self.engine.begin() as connection:
            rows = connection.execute(
                text(
                    "SELECT id, cancel_requested FROM analysis_jobs WHERE state = 'RUNNING' "
                    "AND (lease_expires_at IS NULL OR lease_expires_at <= now())" + step_filter + " FOR UPDATE SKIP LOCKED"
                ),
                values,
            ).mappings().all()
            for stale in rows:
                next_state = JobState.CANCELLED.value if stale["cancel_requested"] else JobState.QUEUED.value
                row = connection.execute(
                    text(
                        "UPDATE analysis_jobs SET state = :state, lease_owner = NULL, lease_expires_at = NULL, "
                        "cancel_requested = CASE WHEN :state = 'CANCELLED' THEN false ELSE cancel_requested END "
                        "WHERE id = :job_id "
                        "RETURNING id, workspace_id, dataset_version_ids, current_step, state, checkpoint_ref, failure_code, created_at, parent_job_id, job_group_id"
                    ),
                    {"job_id": stale["id"], "state": next_state},
                ).mappings().one()
                connection.execute(
                    text("INSERT INTO job_events (id, job_id, previous_state, next_state) VALUES (:id, :job_id, 'RUNNING', :next_state)"),
                    {"id": str(uuid4()), "job_id": stale["id"], "next_state": next_state},
                )
                if next_state == JobState.QUEUED.value:
                    recovered.append(self._to_job(row))
        return recovered

    def increment_retry(self, job_id: str) -> int:
        with self.engine.begin() as connection:
            value = connection.execute(
                text("UPDATE analysis_jobs SET retry_count = retry_count + 1 WHERE id = :id RETURNING retry_count"),
                {"id": job_id},
            ).scalar_one_or_none()
        if value is None:
            raise KeyError("Job not found")
        return int(value)

    def decrement_retry(self, job_id: str) -> int:
        with self.engine.begin() as connection:
            value = connection.execute(
                text("UPDATE analysis_jobs SET retry_count = GREATEST(retry_count - 1, 0) WHERE id = :id RETURNING retry_count"),
                {"id": job_id},
            ).scalar_one_or_none()
        if value is None:
            raise KeyError("Job not found")
        return int(value)

    def retry_count(self, job_id: str) -> int:
        with self.engine.connect() as connection:
            value = connection.execute(
                text("SELECT retry_count FROM analysis_jobs WHERE id = :id"), {"id": job_id}
            ).scalar_one_or_none()
        if value is None:
            raise KeyError("Job not found")
        return int(value)

    @staticmethod
    def _to_job(row) -> WorkflowJob:
        versions = row["dataset_version_ids"]
        if isinstance(versions, str):
            versions = json.loads(versions)
        return WorkflowJob(
            id=str(row["id"]),
            workspace_id=str(row["workspace_id"]),
            dataset_version_ids=versions,
            state=row["state"],
            checkpoint_ref=row["checkpoint_ref"],
            failure_code=row.get("failure_code"),
            current_step=row.get("current_step") or "import",
            created_at=row["created_at"].isoformat() if row.get("created_at") else None,
            parent_job_id=str(row["parent_job_id"]) if row.get("parent_job_id") else None,
            job_group_id=str(row["job_group_id"]) if row.get("job_group_id") else None,
        )
