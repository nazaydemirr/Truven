from app.models.workflow import WorkflowRepository
from app.models.workflow import PostgresWorkflowRepository
from app.models.identity import PostgresWorkspaceRepository
from app.db import create_database_engine
from app.worker.orchestrator import DurableOrchestrator
from app.worker.runner import WorkerRunner
from app.worker.redis_queue import RedisJobQueue
from app.core.errors import ErrorCode, TruvenError
from importlib import import_module
import json
from os import getenv
from pathlib import Path
from threading import Event
import pytest


def test_retry_resumes_job_from_saved_checkpoint_without_duplicate_enqueue():
    workflows = WorkflowRepository()
    orchestrator = DurableOrchestrator(workflows, max_retries=1)
    job = orchestrator.enqueue("ws_1", ["dsv_1"], idempotency_key="import-1")
    duplicate = orchestrator.enqueue("ws_1", ["dsv_1"], idempotency_key="import-1")
    workflows.save_checkpoint(job.id, "checkpoint://parse/rows-100")

    result = orchestrator.run_next(lambda _: (_ for _ in ()).throw(TimeoutError("temporary timeout")))

    assert duplicate.id == job.id
    assert result.state == "QUEUED"
    assert orchestrator.next_checkpoint(job.id) == "checkpoint://parse/rows-100"
    assert orchestrator.pending_count == 1


def test_cancel_requested_while_running_stops_at_safe_checkpoint():
    workflows = WorkflowRepository()
    orchestrator = DurableOrchestrator(workflows)
    job = orchestrator.enqueue("ws_1", ["dsv_1"], idempotency_key="import-2")

    result = orchestrator.run_next(lambda active_job: orchestrator.request_cancel(active_job.id))

    assert result.state == "CANCELLED"
    assert orchestrator.next_checkpoint(job.id) is None


def test_repository_turns_the_next_running_transition_into_cancellation():
    workflows = WorkflowRepository()
    job = workflows.create_job("workspace", ["dsv_1"])
    workflows.transition(job.id, "RUNNING")

    workflows.request_cancel(job.id)
    result = workflows.transition(job.id, "COMPLETED")

    assert result.state == "CANCELLED"
    assert workflows.is_cancel_requested(job.id) is False


def test_worker_runner_processes_available_jobs_without_browser_connection():
    workflows = WorkflowRepository()
    orchestrator = DurableOrchestrator(workflows)
    orchestrator.enqueue("ws_1", ["dsv_1"], idempotency_key="import-3")

    processed = WorkerRunner(orchestrator).drain(lambda _: None)

    assert [job.state for job in processed] == ["COMPLETED"]


def test_worker_runner_consumes_a_redis_job_and_completes_its_persistent_workflow():
    class Queue:
        def dequeue(self):
            return "job_from_redis"

    class Workflows:
        def __init__(self):
            self.transitions = []

        def get(self, job_id):
            return type("Job", (), {"id": job_id, "state": "QUEUED"})()

        def transition(self, job_id, state):
            self.transitions.append((job_id, state))
            return type("Job", (), {"id": job_id, "state": state})()

    runner = WorkerRunner(None)
    completed = runner.process_one_from_queue(Queue(), Workflows(), lambda _: None)

    assert completed.state == "COMPLETED"


def test_worker_runner_survives_queue_outage_without_repeating_sensitive_logs(caplog):
    outcomes = [
        ConnectionError("redis://user:secret@internal"),
        ConnectionError("redis://user:secret@internal"),
        None,
    ]

    class Queue:
        def dequeue(self):
            outcome = outcomes.pop(0)
            if isinstance(outcome, Exception):
                raise outcome
            return outcome

    runner = WorkerRunner(None)
    with caplog.at_level("INFO", logger="truven.worker.runner"):
        assert runner.process_one_from_queue(Queue(), object(), lambda _: None) is None
        assert runner.process_one_from_queue(Queue(), object(), lambda _: None) is None
        assert runner.process_one_from_queue(Queue(), object(), lambda _: None) is None

    failures = [item for item in caplog.records if item.message == "workflow_queue_dequeue_failed"]
    recoveries = [item for item in caplog.records if item.message == "workflow_queue_recovered"]
    assert len(failures) == 1
    assert failures[0].error_type == "ConnectionError"
    assert len(recoveries) == 1
    assert "redis://user:secret@internal" not in caplog.text


def test_worker_runner_marks_persistent_job_failed_when_handler_errors(caplog):
    class Queue:
        def dequeue(self):
            return "job_failure"

    class Workflows:
        def __init__(self):
            self.failure_code = None

        def get(self, job_id):
            return type("Job", (), {"id": job_id, "state": "QUEUED"})()

        def transition(self, job_id, state):
            return type("Job", (), {"id": job_id, "state": state})()

        def fail(self, job_id, error_code):
            self.failure_code = error_code
            return type("Job", (), {"id": job_id, "state": "FAILED", "failure_code": error_code})()

    runner = WorkerRunner(None)
    workflows = Workflows()
    with caplog.at_level("WARNING", logger="truven.worker.runner"):
        result = runner.process_one_from_queue(Queue(), workflows, lambda _: (_ for _ in ()).throw(RuntimeError("internal implementation detail")))

    assert result.state == "FAILED"
    assert workflows.failure_code == ErrorCode.WORKFLOW_TIMEOUT.value
    assert "internal implementation detail" not in result.failure_code
    warning = next(item for item in caplog.records if item.message == "workflow_handler_failed")
    assert warning.job_id == "job_failure"
    assert warning.error_code == ErrorCode.WORKFLOW_TIMEOUT.value
    assert warning.error_type == "RuntimeError"
    assert "internal implementation detail" not in caplog.text


def test_worker_runner_survives_failure_state_persistence_error(caplog):
    class Queue:
        def dequeue(self):
            return "job_failure_persistence"

    class Workflows:
        def get(self, job_id):
            return type("Job", (), {"id": job_id, "state": "QUEUED"})()

        def transition(self, job_id, state):
            return type("Job", (), {"id": job_id, "state": state})()

        def fail(self, job_id, error_code):
            raise ConnectionError("postgresql://user:secret@internal")

    with caplog.at_level("WARNING", logger="truven.worker.runner"):
        result = WorkerRunner(None).process_one_from_queue(
            Queue(), Workflows(), lambda _: (_ for _ in ()).throw(RuntimeError("private handler context"))
        )

    assert result is None
    warning = next(item for item in caplog.records if item.message == "workflow_failure_persistence_failed")
    assert warning.job_id == "job_failure_persistence"
    assert warning.error_code == ErrorCode.WORKFLOW_TIMEOUT.value
    assert warning.error_type == "ConnectionError"
    assert "private handler context" not in caplog.text
    assert "postgresql://user:secret@internal" not in caplog.text


def test_worker_runner_survives_completion_state_persistence_error(caplog):
    handled = []

    class Queue:
        def dequeue(self):
            return "job_completion_persistence"

    class Workflows:
        def claim(self, job_id, lease_owner, lease_seconds):
            return type("Job", (), {"id": job_id, "state": "RUNNING"})()

        def transition(self, job_id, state):
            raise ConnectionError("postgresql://user:secret@internal")

    with caplog.at_level("WARNING", logger="truven.worker.runner"):
        result = WorkerRunner(None).process_one_from_queue(
            Queue(),
            Workflows(),
            lambda job: handled.append(job.id),
            lease_owner="worker-1",
            lease_seconds=60,
        )

    assert result is None
    assert handled == ["job_completion_persistence"]
    warning = next(item for item in caplog.records if item.message == "workflow_completion_persistence_failed")
    assert warning.job_id == "job_completion_persistence"
    assert warning.error_type == "ConnectionError"
    assert "postgresql://user:secret@internal" not in caplog.text


def test_worker_runner_requeues_dequeued_job_when_database_claim_fails(caplog):
    handled = []

    class Queue:
        def __init__(self):
            self.enqueued = []

        def dequeue(self):
            return "job_claim_failure"

        def enqueue(self, job_id):
            self.enqueued.append(job_id)

    class Workflows:
        def claim(self, job_id, lease_owner, lease_seconds):
            raise ConnectionError("postgresql://user:secret@internal")

    queue = Queue()
    with caplog.at_level("WARNING", logger="truven.worker.runner"):
        result = WorkerRunner(None).process_one_from_queue(
            queue,
            Workflows(),
            lambda job: handled.append(job),
            lease_owner="worker-1",
            lease_seconds=60,
        )

    assert result is None
    assert queue.enqueued == ["job_claim_failure"]
    assert handled == []
    warning = next(item for item in caplog.records if item.message == "workflow_claim_failed")
    assert warning.job_id == "job_claim_failure"
    assert warning.lease_owner == "worker-1"
    assert warning.error_type == "ConnectionError"
    assert "postgresql://user:secret@internal" not in caplog.text


def test_worker_runner_survives_failed_claim_compensation_for_periodic_recovery(caplog):
    class Queue:
        def dequeue(self):
            return "job_claim_requeue_failure"

        def enqueue(self, _job_id):
            raise ConnectionError("redis://user:secret@internal")

    class Workflows:
        def claim(self, job_id, lease_owner, lease_seconds):
            raise TimeoutError("database secret context")

    with caplog.at_level("WARNING", logger="truven.worker.runner"):
        result = WorkerRunner(None).process_one_from_queue(
            Queue(), Workflows(), lambda _: None, lease_owner="worker-1", lease_seconds=60
        )

    assert result is None
    requeue_warning = next(item for item in caplog.records if item.message == "workflow_claim_requeue_failed")
    assert requeue_warning.job_id == "job_claim_requeue_failure"
    assert requeue_warning.error_type == "ConnectionError"
    assert "database secret context" not in caplog.text
    assert "redis://user:secret@internal" not in caplog.text


def test_worker_runner_renews_its_lease_while_a_handler_is_active():
    renewed = Event()
    heartbeat = Event()

    class Queue:
        def dequeue(self):
            return "job_leased"

    class Workflows:
        def claim(self, job_id, lease_owner, lease_seconds):
            return type("Job", (), {"id": job_id, "state": "RUNNING"})()

        def renew_lease(self, job_id, lease_owner, lease_seconds):
            renewed.set()
            return True

        def transition(self, job_id, state):
            return type("Job", (), {"id": job_id, "state": state})()

        def fail(self, job_id, error_code):
            return type("Job", (), {"id": job_id, "state": "FAILED", "failure_code": error_code})()

    result = WorkerRunner(None, heartbeat=heartbeat.set).process_one_from_queue(
        Queue(), Workflows(), lambda _: heartbeat.wait(0.2), lease_owner="worker-1", lease_seconds=0.03
    )

    assert renewed.is_set()
    assert heartbeat.is_set()
    assert result.state == "COMPLETED"


def test_worker_runner_logs_lease_renewal_failure_without_exposing_error_details(caplog):
    attempted = Event()

    class Queue:
        def dequeue(self):
            return "job_lease_failure"

    class Workflows:
        def claim(self, job_id, lease_owner, lease_seconds):
            return type("Job", (), {"id": job_id, "state": "RUNNING"})()

        def renew_lease(self, job_id, lease_owner, lease_seconds):
            attempted.set()
            raise ConnectionError("redis://user:secret@internal")

        def transition(self, job_id, state):
            return type("Job", (), {"id": job_id, "state": state})()

        def fail(self, job_id, error_code):
            return type("Job", (), {"id": job_id, "state": "FAILED", "failure_code": error_code})()

    with caplog.at_level("WARNING", logger="truven.worker.runner"):
        result = WorkerRunner(None).process_one_from_queue(
            Queue(), Workflows(), lambda _: attempted.wait(0.2), lease_owner="worker-1", lease_seconds=0.03
        )

    assert attempted.is_set()
    assert result.state == "COMPLETED"
    warning = next(item for item in caplog.records if item.message == "workflow_lease_renewal_failed")
    assert warning.job_id == "job_lease_failure"
    assert warning.lease_owner == "worker-1"
    assert warning.error_type == "ConnectionError"
    assert "redis://user:secret@internal" not in caplog.text


def test_stale_running_job_is_requeued_but_active_lease_is_preserved():
    workflows = WorkflowRepository()
    stale = workflows.create_job("workspace", ["dsv_stale"])
    active = workflows.create_job("workspace", ["dsv_active"])
    workflows.claim(stale.id, "worker-old", 0)
    workflows.claim(active.id, "worker-live", 60)

    recovered = workflows.recover_stale_running()

    assert [job.id for job in recovered] == [stale.id]
    assert workflows.get(stale.id).state == "QUEUED"
    assert workflows.get(active.id).state == "RUNNING"


def test_stale_running_job_with_pending_cancellation_is_not_requeued():
    workflows = WorkflowRepository()
    job = workflows.create_job("workspace", ["dsv_cancel"])
    workflows.claim(job.id, "worker-old", 0)
    workflows.request_cancel(job.id)

    recovered = workflows.recover_stale_running()

    assert recovered == []
    assert workflows.get(job.id).state == "CANCELLED"
    assert workflows.is_cancel_requested(job.id) is False


def test_import_worker_scope_excludes_other_queued_and_stale_job_types():
    workflows = WorkflowRepository()
    queued_import = workflows.create_job("workspace", ["dsv_import"], current_step="import")
    queued_report = workflows.create_job("workspace", ["insight"], current_step="manager-report-planning")
    stale_import = workflows.create_job("workspace", ["dsv_stale"], current_step="import")
    stale_report = workflows.create_job("workspace", ["insight"], current_step="manager-report-rendering")
    workflows.claim(stale_import.id, "worker-old", 0)
    workflows.claim(stale_report.id, "api-task", 0)

    recovered = workflows.recover_stale_running(current_step="import")
    queued = workflows.list_queued(current_step="import")

    assert [job.id for job in recovered] == [stale_import.id]
    assert [job.id for job in queued] == [queued_import.id, stale_import.id]
    assert workflows.get(queued_report.id).state == "QUEUED"
    assert workflows.get(stale_report.id).state == "RUNNING"


def test_worker_runner_keeps_a_classified_import_error_code_without_persisting_its_message():
    class Queue:
        def dequeue(self):
            return "job_bad_csv"

    class Workflows:
        def get(self, job_id):
            return type("Job", (), {"id": job_id, "state": "QUEUED"})()

        def transition(self, job_id, state):
            return type("Job", (), {"id": job_id, "state": state})()

        def fail(self, job_id, error_code):
            return type("Job", (), {"id": job_id, "state": "FAILED", "failure_code": error_code})()

    result = WorkerRunner(None).process_one_from_queue(
        Queue(), Workflows(), lambda _: (_ for _ in ()).throw(TruvenError(ErrorCode.CSV_PARSE_ERROR, "secret parser context"))
    )

    assert result.failure_code == ErrorCode.CSV_PARSE_ERROR.value


def test_worker_package_exposes_an_executable_entrypoint():
    entrypoint = import_module("app.worker.__main__")

    assert callable(entrypoint.main)


def test_worker_shutdown_signal_sets_the_shared_stop_event():
    entrypoint = import_module("app.worker.__main__")
    stop_event = Event()
    handlers = {}

    entrypoint.install_shutdown_handlers(stop_event, lambda signum, handler: handlers.setdefault(signum, handler))
    handlers[entrypoint.SIGTERM](entrypoint.SIGTERM, None)

    assert set(handlers) == {entrypoint.SIGTERM, entrypoint.SIGINT}
    assert stop_event.is_set()


def test_worker_finishes_the_active_job_without_dequeueing_another_after_shutdown():
    entrypoint = import_module("app.worker.__main__")
    stop_event = Event()

    class Runner:
        def __init__(self):
            self.calls = 0

        def process_one_from_queue(self, *_args):
            self.calls += 1
            stop_event.set()
            return object()

    runner = Runner()
    entrypoint.run_worker_loop(
        runner,
        object(),
        object(),
        lambda _job: None,
        "worker-test",
        60,
        stop_event,
        0.25,
        30,
        clock=lambda: 0,
    )

    assert runner.calls == 1


def test_idle_worker_wait_is_interruptible_by_shutdown():
    entrypoint = import_module("app.worker.__main__")

    class StopEvent:
        def __init__(self):
            self.stopped = False
            self.waits = []

        def is_set(self):
            return self.stopped

        def wait(self, timeout):
            self.waits.append(timeout)
            self.stopped = True
            return True

    class Runner:
        def process_one_from_queue(self, *_args):
            return None

    stop_event = StopEvent()
    heartbeats = []
    entrypoint.run_worker_loop(
        Runner(),
        object(),
        object(),
        lambda _job: None,
        "worker-test",
        60,
        stop_event,
        0.25,
        30,
        clock=lambda: 0,
        heartbeat=lambda: heartbeats.append("ready"),
    )

    assert stop_event.waits == [0.25]
    assert heartbeats == ["ready"]


def test_durable_worker_registry_builds_one_complete_handler_map():
    entrypoint = import_module("app.worker.__main__")
    durable_import = object()
    handlers_by_kind = {kind: object() for kind, _steps in entrypoint.DURABLE_STEP_GROUPS}

    handlers_by_step = entrypoint.build_durable_handler_map(durable_import, handlers_by_kind)

    assert tuple(handlers_by_step) == entrypoint.WORKFLOW_STEPS
    assert handlers_by_step["import"] is durable_import
    for kind, steps in entrypoint.DURABLE_STEP_GROUPS:
        assert all(handlers_by_step[step] is handlers_by_kind[kind] for step in steps)


def test_every_durable_worker_step_has_a_frontend_label():
    entrypoint = import_module("app.worker.__main__")
    labels_path = Path(__file__).parents[2] / "frontend" / "src" / "features" / "jobs" / "jobStageLabels.json"
    labels = json.loads(labels_path.read_text(encoding="utf-8"))

    missing = sorted(set(entrypoint.WORKFLOW_STEPS) - set(labels))

    assert missing == []
    assert all(isinstance(labels[step], str) and labels[step].strip() for step in entrypoint.WORKFLOW_STEPS)


def test_durable_worker_registry_rejects_duplicate_step_ownership():
    entrypoint = import_module("app.worker.__main__")

    with pytest.raises(ValueError, match="owned by both first and second"):
        entrypoint.registered_workflow_steps((("first", {"shared-step"}), ("second", {"shared-step"})))


def test_durable_worker_registry_rejects_missing_or_unknown_handlers():
    entrypoint = import_module("app.worker.__main__")

    with pytest.raises(ValueError, match="missing=.*project-import"):
        entrypoint.build_durable_handler_map(object(), {})
    handlers_by_kind = {kind: object() for kind, _steps in entrypoint.DURABLE_STEP_GROUPS}
    handlers_by_kind["unregistered-job"] = object()
    with pytest.raises(ValueError, match="unknown=.*unregistered-job"):
        entrypoint.build_durable_handler_map(object(), handlers_by_kind)


def test_durable_worker_recovers_and_enqueues_only_import_jobs():
    entrypoint = import_module("app.worker.__main__")

    class Workflows:
        def __init__(self):
            self.recovery_steps = []
            self.list_steps = []

        def recover_stale_running(self, current_step=None):
            self.recovery_steps.append(current_step)

        def list_queued(self, current_step=None):
            self.list_steps.append(current_step)
            if current_step in {"import", "import-uploaded"}:
                return [type("Job", (), {"id": "job_{0}".format(current_step)})()]
            return []

    class Queue:
        def __init__(self):
            self.items = []

        def enqueue(self, job_id):
            self.items.append(job_id)

    workflows = Workflows()
    queue = Queue()

    completed = entrypoint.enqueue_recoverable_jobs(workflows, queue)

    assert completed is True
    assert workflows.recovery_steps == list(entrypoint.WORKFLOW_STEPS)
    assert workflows.list_steps == list(entrypoint.WORKFLOW_STEPS)
    assert queue.items == ["job_import", "job_import-uploaded"]


def test_durable_worker_survives_database_recovery_sweep_failure(caplog):
    entrypoint = import_module("app.worker.__main__")

    class Workflows:
        def recover_stale_running(self, current_step=None):
            raise ConnectionError("postgresql://user:secret@internal")

    with caplog.at_level("WARNING", logger="truven.worker.recovery"):
        completed = entrypoint.enqueue_recoverable_jobs(Workflows(), object())

    assert completed is False
    warning = next(item for item in caplog.records if item.message == "workflow_recovery_sweep_failed")
    assert warning.current_step == entrypoint.WORKFLOW_STEPS[0]
    assert warning.error_type == "ConnectionError"
    assert "postgresql://user:secret@internal" not in caplog.text


def test_durable_worker_survives_queue_recovery_sweep_failure(caplog):
    entrypoint = import_module("app.worker.__main__")

    class Workflows:
        def recover_stale_running(self, current_step=None):
            return []

        def list_queued(self, current_step=None):
            return [type("Job", (), {"id": "job_recovery"})()]

    class Queue:
        def enqueue(self, _job_id):
            raise ConnectionError("redis://user:secret@internal")

    with caplog.at_level("WARNING", logger="truven.worker.recovery"):
        completed = entrypoint.enqueue_recoverable_jobs(Workflows(), Queue())

    assert completed is False
    warning = next(item for item in caplog.records if item.message == "workflow_recovery_sweep_failed")
    assert warning.current_step == entrypoint.WORKFLOW_STEPS[0]
    assert warning.error_type == "ConnectionError"
    assert "redis://user:secret@internal" not in caplog.text


class FakeRedisQueueClient:
    def __init__(self, fail_enqueue: bool = False):
        self.values = []
        self.queued = set()
        self.fail_enqueue = fail_enqueue
        self.eval_calls = []

    def eval(self, script, num_keys, *keys_and_args):
        self.eval_calls.append((script, num_keys, *keys_and_args))
        if self.fail_enqueue:
            raise ConnectionError("atomic enqueue unavailable")
        if "redis.call('LREM'" in script:
            _, _, job_id = keys_and_args
            removed = self.values.count(job_id)
            self.values = [value for value in self.values if value != job_id]
            self.queued.discard(job_id)
            return removed
        if len(keys_and_args) == 3:
            _, _, job_id = keys_and_args
            if job_id in self.queued:
                return 0
            self.queued.add(job_id)
            self.values.append(job_id)
            return 1
        if not self.values:
            return None
        job_id = self.values.pop(0)
        self.queued.discard(job_id)
        return job_id

    def llen(self, _):
        return len(self.values)

    def ping(self):
        return True


def test_redis_job_queue_reports_client_readiness():
    queue = RedisJobQueue("redis://local", client=FakeRedisQueueClient())

    assert queue.is_ready() is True


def test_redis_job_queue_shares_job_ids_between_api_and_worker_clients():
    api_queue = RedisJobQueue("redis://local", client=FakeRedisQueueClient())
    worker_queue = RedisJobQueue("redis://local", client=api_queue._client)

    api_queue.enqueue("job_shared")

    assert worker_queue.dequeue() == "job_shared"
    assert api_queue.size == 0


def test_redis_job_queue_does_not_enqueue_the_same_job_id_twice():
    queue = RedisJobQueue("redis://local", client=FakeRedisQueueClient())
    queue.enqueue("job_idempotent")
    queue.enqueue("job_idempotent")

    assert queue.size == 1


def test_redis_job_queue_enqueues_with_one_atomic_server_command():
    client = FakeRedisQueueClient()
    queue = RedisJobQueue("redis://local", queue_name="truven:test:atomic", client=client)

    queue.enqueue("job_atomic")

    assert len(client.eval_calls) == 1
    script, num_keys, queued_set_name, queue_name, job_id = client.eval_calls[0]
    assert num_keys == 2
    assert queued_set_name == "truven:test:atomic:queued"
    assert queue_name == "truven:test:atomic"
    assert job_id == "job_atomic"
    assert "redis.pcall('RPUSH'" in script
    assert "redis.call('SREM'" in script


def test_redis_job_queue_keeps_both_queue_keys_clean_when_atomic_enqueue_fails():
    client = FakeRedisQueueClient(fail_enqueue=True)
    queue = RedisJobQueue("redis://local", client=client)

    with pytest.raises(ConnectionError, match="atomic enqueue unavailable"):
        queue.enqueue("job_failed_enqueue")

    assert client.values == []
    assert client.queued == set()


def test_redis_job_queue_dequeues_and_clears_deduplication_with_one_atomic_command():
    client = FakeRedisQueueClient()
    queue = RedisJobQueue("redis://local", queue_name="truven:test:atomic", client=client)
    queue.enqueue("job_atomic")
    client.eval_calls.clear()

    assert queue.dequeue() == "job_atomic"

    assert client.values == []
    assert client.queued == set()
    assert len(client.eval_calls) == 1
    script, num_keys, queue_name, queued_set_name = client.eval_calls[0]
    assert num_keys == 2
    assert queue_name == "truven:test:atomic"
    assert queued_set_name == "truven:test:atomic:queued"
    assert "redis.call('LPOP'" in script
    assert "redis.call('SREM'" in script


def test_redis_job_queue_discards_a_specific_job_with_one_atomic_command():
    client = FakeRedisQueueClient()
    queue = RedisJobQueue("redis://local", queue_name="truven:test:atomic", client=client)
    queue.enqueue("job_cancelled")
    queue.enqueue("job_kept")
    client.eval_calls.clear()

    assert queue.discard("job_cancelled") is True
    assert queue.discard("job_cancelled") is False
    assert queue.dequeue() == "job_kept"

    script, num_keys, queue_name, queued_set_name, job_id = client.eval_calls[0]
    assert num_keys == 2
    assert queue_name == "truven:test:atomic"
    assert queued_set_name == "truven:test:atomic:queued"
    assert job_id == "job_cancelled"
    assert "redis.call('LREM'" in script
    assert "redis.call('SREM'" in script


def test_redis_job_queue_atomically_dequeues_an_empty_queue():
    client = FakeRedisQueueClient()
    queue = RedisJobQueue("redis://local", client=client)

    assert queue.dequeue() is None
    assert client.values == []
    assert client.queued == set()


@pytest.mark.skipif(not getenv("REDIS_URL"), reason="Requires local Redis")
def test_redis_job_queue_persists_job_id_in_local_redis():
    queue = RedisJobQueue(getenv("REDIS_URL"), queue_name="truven:test:jobs")
    queue.enqueue("job_redis_integration")

    assert queue.dequeue() == "job_redis_integration"


@pytest.mark.skipif(not getenv("DATABASE_URL"), reason="Requires container PostgreSQL")
def test_worker_restart_recovers_queued_postgres_job():
    engine = create_database_engine(getenv("DATABASE_URL"))
    identity = PostgresWorkspaceRepository(engine)
    workspace = identity.create_workspace("Durable recovery")
    workflows = PostgresWorkflowRepository(engine)
    job = workflows.create_job(workspace.id, ["dsv_recover"], "durable-recovery")
    orchestrator = DurableOrchestrator(workflows)

    recovered = orchestrator.recover_pending()

    assert job.id in [item.id for item in recovered]
    processed = WorkerRunner(orchestrator).drain(lambda _: None)
    assert next(item for item in processed if item.id == job.id).state == "COMPLETED"


@pytest.mark.skipif(not getenv("DATABASE_URL"), reason="Requires container PostgreSQL")
def test_persistent_cancel_request_stops_recovered_job_at_safe_point():
    engine = create_database_engine(getenv("DATABASE_URL"))
    identity = PostgresWorkspaceRepository(engine)
    workspace = identity.create_workspace("Durable cancel")
    workflows = PostgresWorkflowRepository(engine)
    job = workflows.create_job(workspace.id, ["dsv_cancel"], "durable-cancel")
    workflows.save_checkpoint(job.id, "checkpoint://import/validated")
    orchestrator = DurableOrchestrator(workflows)
    orchestrator.request_cancel(job.id)
    orchestrator.recover_pending()

    result = WorkerRunner(orchestrator).drain(lambda _: None)

    assert next(item for item in result if item.id == job.id).state == "CANCELLED"
    assert workflows.get(job.id).checkpoint_ref == "checkpoint://import/validated"


@pytest.mark.skipif(not getenv("DATABASE_URL"), reason="Requires container PostgreSQL")
def test_retry_budget_is_preserved_in_postgres_after_worker_restart():
    engine = create_database_engine(getenv("DATABASE_URL"))
    identity = PostgresWorkspaceRepository(engine)
    workspace = identity.create_workspace("Durable retry")
    workflows = PostgresWorkflowRepository(engine)
    job = workflows.create_job(workspace.id, ["dsv_retry"], "durable-retry")
    orchestrator = DurableOrchestrator(workflows, max_retries=1)
    orchestrator.recover_pending()

    orchestrator.run_next(lambda _: (_ for _ in ()).throw(TimeoutError("retry once")))

    assert workflows.retry_count(job.id) == 1
