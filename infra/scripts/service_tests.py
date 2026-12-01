#!/usr/bin/env python3
"""Run service integration tests in a fresh project and always remove its stores."""
import os
from pathlib import Path
import re
import subprocess
from uuid import uuid4


ROOT = Path(__file__).resolve().parents[2]


def test_environment():
    return {key: value for key, value in os.environ.items()
            if not key.startswith(("TRUVEN_", "POSTGRES_", "MINIO_", "S3_", "COMPOSE_"))
            and key not in ("DATABASE_URL", "REDIS_URL")}


def compose_command(project, *args):
    if not re.fullmatch(r"truven-tests-[0-9a-f]{12}", project):
        raise ValueError("Only a generated service-test project may be managed")
    return ["docker", "compose", "--file", str(ROOT / "docker-compose.yml"),
            "--project-directory", str(ROOT), "--env-file", str(ROOT / ".env.example"),
            "--project-name", project, "--profile", "test", *args]


def main():
    project = "truven-tests-" + uuid4().hex[:12]
    env = test_environment()
    print("Disposable service tests: " + project, flush=True)
    try:
        result = subprocess.run(compose_command(project, "run", "--build", "--rm", "-T", "db-test"),
                                cwd=ROOT, env=env)
    finally:
        cleanup = subprocess.run(compose_command(project, "down", "--volumes", "--remove-orphans"),
                                 cwd=ROOT, env=env)
    return result.returncode or cleanup.returncode


if __name__ == "__main__":
    raise SystemExit(main())
