import pytest

from app.core.workflows import JobState
from app.models.workflow import WorkflowRepository
from app.services.job_control import JobRetryBudgetExhausted, JobRetryUnavailable, prepare_failed_job_retry, retry_durable_import


class Queue:
    def __init__(self, fail: bool = False):
        self.fail = fail
        self.items = []

    def enqueue(self, job_id: str) -> None:
        if self.fail:
            raise ConnectionError("queue unavailable")
        self.items.append(job_id)


def failed_job(workflows: WorkflowRepository, step: str = "import"):
    job = workflows.create_job("workspace", ["dsv_1"], current_step=step)
    workflows.transition(job.id, JobState.RUNNING.value)
    return workflows.fail(job.id, "CSV_PARSE_ERROR")


def test_failed_durable_import_is_requeued_with_the_same_job_id():
    workflows = WorkflowRepository()
    job = failed_job(workflows)
    queue = Queue()

    queued, retry_count = retry_durable_import(job, workflows, queue)

    assert queued.id == job.id
    assert queued.state == "QUEUED"
    assert retry_count == 1
    assert queue.items == [job.id]


def test_non_import_background_work_is_not_retried_without_persisted_inputs():
    workflows = WorkflowRepository()
    job = failed_job(workflows, "ask-ai-answering")

    with pytest.raises(JobRetryUnavailable):
        retry_durable_import(job, workflows, Queue())


def test_manual_retry_budget_is_bounded():
    workflows = WorkflowRepository()
    queue = Queue()
    job = failed_job(workflows)
    for _ in range(2):
        queued, _ = retry_durable_import(job, workflows, queue)
        workflows.transition(queued.id, "RUNNING")
        job = workflows.fail(queued.id, "CSV_PARSE_ERROR")

    with pytest.raises(JobRetryBudgetExhausted):
        retry_durable_import(job, workflows, queue)


def test_queue_failure_restores_failed_state_without_spending_retry_budget():
    workflows = WorkflowRepository()
    job = failed_job(workflows)

    with pytest.raises(ConnectionError):
        retry_durable_import(job, workflows, Queue(fail=True), max_retries=1)

    assert workflows.get(job.id).state == "FAILED"
    assert workflows.retry_count(job.id) == 0

    queued, retry_count = retry_durable_import(workflows.get(job.id), workflows, Queue(), max_retries=1)

    assert queued.state == "QUEUED"
    assert retry_count == 1


def test_generic_failed_job_retry_reuses_the_job_and_counts_attempts():
    workflows = WorkflowRepository()
    job = failed_job(workflows, "ai-explanation-generating")

    queued, retry_count = prepare_failed_job_retry(job, workflows)

    assert queued.id == job.id
    assert queued.state == "QUEUED"
    assert retry_count == 1
