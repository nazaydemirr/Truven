from collections import deque
from typing import Callable, Dict, List, Optional

from app.models.workflow import WorkflowJob


class DurableOrchestrator:
    """In-process queue contract with explicit retry, cancel and checkpoint semantics."""

    def __init__(self, workflows, max_retries: int = 2):
        self._workflows = workflows
        self._max_retries = max_retries
        self._queue: deque[str] = deque()
        self._idempotency: Dict[tuple[str, str], str] = {}
        self._retries: Dict[str, int] = {}
        self._cancel_requested: set[str] = set()

    @property
    def pending_count(self) -> int:
        return len(self._queue)

    def enqueue(self, workspace_id: str, dataset_version_ids: List[str], idempotency_key: str) -> WorkflowJob:
        key = (workspace_id, idempotency_key)
        if key in self._idempotency:
            return self._workflows._get(self._idempotency[key])
        job = self._workflows.create_job(workspace_id, dataset_version_ids)
        self._idempotency[key] = job.id
        self._queue.append(job.id)
        self._retries[job.id] = 0
        return job

    def request_cancel(self, job_id: str) -> None:
        self._workflows.request_cancel(job_id)
        self._cancel_requested.add(job_id)

    def recover_pending(self) -> List[WorkflowJob]:
        recovered = []
        queued_ids = set(self._queue)
        for job in self._workflows.list_queued():
            if job.id not in queued_ids:
                self._queue.append(job.id)
                self._retries[job.id] = self._workflows.retry_count(job.id)
                recovered.append(job)
        return recovered

    def next_checkpoint(self, job_id: str) -> Optional[str]:
        return self._workflows._get(job_id).checkpoint_ref

    def run_next(self, handler: Callable[[WorkflowJob], None]) -> WorkflowJob:
        job_id = self._queue.popleft()
        active = self._workflows.transition(job_id, "RUNNING")
        try:
            handler(active)
        except TimeoutError:
            failed = self._workflows.transition(job_id, "FAILED")
            retries = self._workflows.increment_retry(job_id)
            self._retries[job_id] = retries
            if retries > self._max_retries:
                return failed
            queued = self._workflows.transition(job_id, "QUEUED")
            self._queue.append(job_id)
            return queued
        if job_id in self._cancel_requested or self._workflows.is_cancel_requested(job_id):
            # Recovered jobs can carry a persisted cancellation request from a
            # previous worker process, so the local set may not contain it.
            self._cancel_requested.discard(job_id)
            return self._workflows.transition(job_id, "CANCELLED")
        return self._workflows.transition(job_id, "COMPLETED")
