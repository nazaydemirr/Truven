from contextlib import contextmanager
import logging
from threading import Event, Thread
from typing import Callable, List

from app.models.workflow import WorkflowJob
from app.core.errors import ErrorCode, TruvenError


LOGGER = logging.getLogger("truven.worker.runner")


def persist_workflow_failure(workflows, job_id: str, error_code: str):
    try:
        return workflows.fail(job_id, error_code)
    except Exception as error:
        LOGGER.warning(
            "workflow_failure_persistence_failed",
            extra={
                "job_id": job_id,
                "error_code": error_code,
                "error_type": type(error).__name__,
            },
        )
        return None


class WorkerRunner:
    """Runs queued work independently from a browser or API connection."""

    def __init__(self, orchestrator, heartbeat=None):
        self._orchestrator = orchestrator
        self._heartbeat = heartbeat
        self._queue_failure_active = False

    def drain(self, handler: Callable[[WorkflowJob], None]) -> List[WorkflowJob]:
        processed = []
        while self._orchestrator.pending_count:
            processed.append(self._orchestrator.run_next(handler))
        return processed

    def process_one_from_queue(self, queue, workflows, handler: Callable[[WorkflowJob], None], lease_owner: str = "", lease_seconds: float = 60.0):
        """Consume one cross-process queue message and persist its state transitions."""
        try:
            job_id = queue.dequeue()
        except Exception as error:
            if not self._queue_failure_active:
                LOGGER.warning(
                    "workflow_queue_dequeue_failed",
                    extra={"error_type": type(error).__name__},
                )
            self._queue_failure_active = True
            return None
        if self._queue_failure_active:
            LOGGER.info("workflow_queue_recovered")
            self._queue_failure_active = False
        if job_id is None:
            return None
        if lease_owner and hasattr(workflows, "claim"):
            try:
                active = workflows.claim(job_id, lease_owner, lease_seconds)
            except Exception as error:
                LOGGER.warning(
                    "workflow_claim_failed",
                    extra={
                        "job_id": job_id,
                        "lease_owner": lease_owner,
                        "error_type": type(error).__name__,
                    },
                )
                try:
                    queue.enqueue(job_id)
                except Exception as requeue_error:
                    LOGGER.warning(
                        "workflow_claim_requeue_failed",
                        extra={
                            "job_id": job_id,
                            "error_type": type(requeue_error).__name__,
                        },
                    )
                return None
            if active is None:
                return workflows.get(job_id)
        else:
            job = workflows.get(job_id)
            if job.state != "QUEUED":
                return job
            active = workflows.transition(job_id, "RUNNING")
        with renewing_lease(workflows, job_id, lease_owner, lease_seconds, heartbeat=self._heartbeat):
            try:
                handler(active)
            except TruvenError as error:
                return persist_workflow_failure(workflows, job_id, error.code.value)
            except Exception as error:
                LOGGER.warning(
                    "workflow_handler_failed",
                    extra={
                        "job_id": job_id,
                        "error_code": ErrorCode.WORKFLOW_TIMEOUT.value,
                        "error_type": type(error).__name__,
                    },
                )
                return persist_workflow_failure(workflows, job_id, ErrorCode.WORKFLOW_TIMEOUT.value)
            try:
                return workflows.transition(job_id, "COMPLETED")
            except Exception as error:
                LOGGER.warning(
                    "workflow_completion_persistence_failed",
                    extra={
                        "job_id": job_id,
                        "error_type": type(error).__name__,
                    },
                )
                return None


@contextmanager
def renewing_lease(workflows, job_id: str, lease_owner: str, lease_seconds: float, heartbeat=None):
    if not lease_owner or not hasattr(workflows, "renew_lease"):
        yield
        return
    stopped = Event()

    def renew() -> None:
        interval = max(0.01, lease_seconds / 3)
        while not stopped.wait(interval):
            try:
                if not workflows.renew_lease(job_id, lease_owner, lease_seconds):
                    return
            except Exception as error:
                LOGGER.warning(
                    "workflow_lease_renewal_failed",
                    extra={
                        "job_id": job_id,
                        "lease_owner": lease_owner,
                        "error_type": type(error).__name__,
                    },
                )
                return
            if heartbeat is not None:
                try:
                    heartbeat()
                except Exception as error:
                    LOGGER.warning(
                        "worker_heartbeat_update_failed",
                        extra={"error_type": type(error).__name__},
                    )
                    return

    thread = Thread(target=renew, name="workflow-lease-{0}".format(job_id), daemon=True)
    thread.start()
    try:
        yield
    finally:
        stopped.set()
        thread.join(timeout=max(0.01, lease_seconds / 3))
