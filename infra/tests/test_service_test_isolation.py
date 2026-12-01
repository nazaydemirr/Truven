"""Guard the real application stores against service-test pollution."""
import json
import os
from pathlib import Path
import runpy
import subprocess
from types import SimpleNamespace

import pytest


ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "infra/scripts/service_tests.py"


@pytest.fixture(scope="module")
def config():
    env = os.environ.copy()
    env.update(DATABASE_URL="postgresql://live/private", REDIS_URL="redis://live:6379/0",
               S3_ENDPOINT_URL="https://live.example", S3_BUCKET="live-bucket",
               MINIO_ROOT_USER="live-user", MINIO_ROOT_PASSWORD="live-password")
    result = subprocess.run(["docker", "compose", "--file", str(ROOT / "docker-compose.yml"),
        "--env-file", str(ROOT / ".env.example"), "--profile", "test", "config", "--format", "json"],
        env=env, capture_output=True, check=True)
    return json.loads(result.stdout)


def test_test_clients_cannot_inherit_live_store_connections(config):
    env = config["services"]["db-test"]["environment"]
    assert env["DATABASE_URL"] == "postgresql+psycopg://test:test-only-password@postgres-test:5432/truven_test"
    assert env["REDIS_URL"] == "redis://redis-test:6379/0"
    assert env["S3_ENDPOINT_URL"] == "http://minio-test:9000"
    assert env["S3_BUCKET"] == "truven-test"
    assert env["S3_ACCESS_KEY"] == "test-only"
    assert env["S3_SECRET_KEY"] == "test-only-password"
    assert env["TRUVEN_LLM_API_KEY"] == ""
    assert config["services"]["migrate-test"]["environment"]["DATABASE_URL"] == env["DATABASE_URL"]


@pytest.mark.parametrize("service", ["db-test", "migrate-test", "postgres-test", "redis-test", "minio-test"])
def test_test_dependencies_have_no_route_or_port_into_the_application(config, service):
    services = config["services"]
    test = services[service]
    assert test["profiles"] == ["test"]
    assert set(test["networks"]) == {"test-backend"}
    assert not test.get("ports")
    assert all(name.endswith("-test") for name in test.get("depends_on", {}))
    for runtime in ("api", "worker", "postgres", "redis", "minio"):
        assert set(test["networks"]).isdisjoint(services[runtime]["networks"])
    assert config["networks"]["test-backend"]["internal"] is True


@pytest.mark.parametrize("service", ["postgres-test", "redis-test", "minio-test"])
def test_test_stores_use_disposable_memory_instead_of_application_volumes(config, service):
    test = config["services"][service]
    assert not test.get("volumes")
    assert test["tmpfs"]


@pytest.mark.parametrize("project", ["truven", "truven-tests-", "truven-tests-../live"])
def test_service_test_cleanup_rejects_application_project_names(project):
    module = runpy.run_path(str(SCRIPT))
    with pytest.raises(ValueError):
        module["compose_command"](project, "down", "--volumes")


def test_service_test_runner_ignores_local_compose_and_connection_overrides(monkeypatch):
    monkeypatch.setenv("COMPOSE_FILE", "/live/compose.yml")
    monkeypatch.setenv("COMPOSE_PROFILES", "production")
    monkeypatch.setenv("DATABASE_URL", "postgresql://live/private")
    monkeypatch.setenv("TRUVEN_LLM_API_KEY", "live-key")
    module = runpy.run_path(str(SCRIPT))
    env = module["test_environment"]()
    assert "DATABASE_URL" not in env
    assert "TRUVEN_LLM_API_KEY" not in env
    assert "COMPOSE_FILE" not in env
    assert "COMPOSE_PROFILES" not in env
    command = module["compose_command"]("truven-tests-012345abcdef", "run", "--rm", "db-test")
    assert command[command.index("--env-file") + 1] == str(ROOT / ".env.example")
    assert command[command.index("--project-name") + 1] == "truven-tests-012345abcdef"


@pytest.mark.parametrize("test_exit,cleanup_exit,expected", [(0, 0, 0), (1, 0, 1), (0, 1, 1)])
def test_runner_cleans_up_after_tests_and_preserves_failure(monkeypatch, test_exit, cleanup_exit, expected):
    module = runpy.run_path(str(SCRIPT))
    calls = []

    def run(command, **kwargs):
        calls.append(command)
        return SimpleNamespace(returncode=test_exit if len(calls) == 1 else cleanup_exit)

    monkeypatch.setattr(module["subprocess"], "run", run)
    assert module["main"]() == expected
    assert calls[0][-5:] == ["run", "--build", "--rm", "-T", "db-test"]
    assert calls[1][-3:] == ["down", "--volumes", "--remove-orphans"]
    assert calls[0][calls[0].index("--project-name") + 1] == calls[1][calls[1].index("--project-name") + 1]
