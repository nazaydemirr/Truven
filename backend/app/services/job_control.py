from app.core.errors import ErrorCode
from app.core.workflows import JobState


MAX_MANUAL_RETRIES = 2


class JobRetryUnavailable(ValueError):
    pass


class JobRetryBudgetExhausted(ValueError):
    pass


def is_durable_import_retry(job) -> bool:
    state = job.state.value if isinstance(job.state, JobState) else job.state
    return state == JobState.FAILED.value and job.current_step == "import" and bool(job.dataset_version_ids)


def prepare_failed_job_retry(job, workflows, max_retries: int = MAX_MANUAL_RETRIES):
    state = job.state.value if isinstance(job.state, JobState) else job.state
    if state != JobState.FAILED.value:
        raise JobRetryUnavailable("Only failed jobs can be retried")
    if workflows.retry_count(job.id) >= max_retries:
        raise JobRetryBudgetExhausted("Retry limit reached for this job")

    retry_count = workflows.increment_retry(job.id)
    queued = workflows.transition(job.id, JobState.QUEUED.value)
    return queued, retry_count


def retry_durable_import(job, workflows, queue, max_retries: int = MAX_MANUAL_RETRIES):
    if not is_durable_import_retry(job):
        raise JobRetryUnavailable("Only failed durable import jobs can be retried safely")
    queued, retry_count = prepare_failed_job_retry(job, workflows, max_retries)
    try:
        queue.enqueue(job.id)
    except Exception:
        workflows.decrement_retry(job.id)
        workflows.fail(job.id, ErrorCode.WORKFLOW_TIMEOUT.value)
        raise
    return queued, retry_count
