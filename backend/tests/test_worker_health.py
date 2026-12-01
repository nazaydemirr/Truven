from types import SimpleNamespace

from app.worker.health import heartbeat_is_fresh, mark_worker_heartbeat, worker_is_ready


def test_worker_health_requires_a_fresh_loop_heartbeat(tmp_path):
    heartbeat = tmp_path / "worker-ready"

    assert heartbeat_is_fresh(str(heartbeat), 30, now=lambda: 100) is False

    mark_worker_heartbeat(str(heartbeat))
    modified = heartbeat.stat().st_mtime

    assert heartbeat_is_fresh(str(heartbeat), 30, now=lambda: modified + 30) is True
    assert heartbeat_is_fresh(str(heartbeat), 30, now=lambda: modified + 31) is False


def test_worker_health_checks_database_queue_and_object_storage(tmp_path):
    heartbeat = tmp_path / "worker-ready"
    mark_worker_heartbeat(str(heartbeat))
    modified = heartbeat.stat().st_mtime
    engine = object()
    queue = SimpleNamespace(is_ready=lambda: True)
    storage = SimpleNamespace(is_ready=lambda: True)
    settings = SimpleNamespace(database_url="postgresql://db", redis_url="redis://queue")

    ready = worker_is_ready(
        settings,
        str(heartbeat),
        30,
        now=lambda: modified,
        engine_factory=lambda url: engine if url == settings.database_url else None,
        database_ready=lambda candidate: candidate is engine,
        queue_factory=lambda url: queue if url == settings.redis_url else None,
        storage_factory=lambda candidate: storage if candidate is settings else None,
    )

    assert ready is True


def test_worker_health_fails_closed_without_exposing_provider_errors(tmp_path):
    heartbeat = tmp_path / "worker-ready"
    mark_worker_heartbeat(str(heartbeat))
    modified = heartbeat.stat().st_mtime
    settings = SimpleNamespace(database_url="postgresql://db", redis_url="redis://queue")

    def unavailable(_url):
        raise ConnectionError("redis://user:secret@internal")

    ready = worker_is_ready(
        settings,
        str(heartbeat),
        30,
        now=lambda: modified,
        engine_factory=lambda _url: object(),
        database_ready=lambda _engine: True,
        queue_factory=unavailable,
    )

    assert ready is False
