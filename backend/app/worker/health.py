"""Dependency and loop-progress health probe for the durable worker."""
from os import getenv
from pathlib import Path
from time import time

from app.config import load_settings
from app.db import create_database_engine, database_is_ready
from app.services.storage import build_object_storage
from app.worker.redis_queue import RedisJobQueue


DEFAULT_HEALTH_PATH = "/tmp/truven-worker-ready"
DEFAULT_MAX_AGE_SECONDS = 75.0


def mark_worker_heartbeat(path: str = DEFAULT_HEALTH_PATH) -> None:
    heartbeat = Path(path)
    heartbeat.parent.mkdir(parents=True, exist_ok=True)
    heartbeat.touch()


def heartbeat_is_fresh(path: str, max_age_seconds: float, now=time) -> bool:
    if max_age_seconds <= 0:
        return False
    try:
        age = now() - Path(path).stat().st_mtime
    except OSError:
        return False
    return 0 <= age <= max_age_seconds


def worker_is_ready(
    settings,
    heartbeat_path: str,
    max_age_seconds: float,
    now=time,
    engine_factory=create_database_engine,
    database_ready=database_is_ready,
    queue_factory=RedisJobQueue,
    storage_factory=build_object_storage,
) -> bool:
    if not (settings.database_url and settings.redis_url):
        return False
    if not heartbeat_is_fresh(heartbeat_path, max_age_seconds, now=now):
        return False
    try:
        engine = engine_factory(settings.database_url)
        if not database_ready(engine):
            return False
        if not queue_factory(settings.redis_url).is_ready():
            return False
        if not storage_factory(settings).is_ready():
            return False
    except Exception:
        return False
    return True


def main() -> None:
    ready = worker_is_ready(
        load_settings(),
        getenv("TRUVEN_WORKER_HEALTH_PATH", DEFAULT_HEALTH_PATH),
        float(getenv("TRUVEN_WORKER_HEALTH_MAX_AGE_SECONDS", str(DEFAULT_MAX_AGE_SECONDS))),
    )
    raise SystemExit(0 if ready else 1)


if __name__ == "__main__":
    main()
