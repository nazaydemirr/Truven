import runpy
from pathlib import Path
import json
import os
import subprocess

import pytest


SCRIPT = Path(__file__).parents[1] / "scripts" / "local_release_check.py"


def test_rehearsal_environment_cannot_inherit_live_connections_or_llm_keys(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql://live/private")
    monkeypatch.setenv("S3_ENDPOINT_URL", "https://live.example")
    monkeypatch.setenv("TRUVEN_LLM_API_KEY", "live-key")
    monkeypatch.setenv("COMPOSE_FILE", "/unrelated/compose.yml")
    module = runpy.run_path(str(SCRIPT))
    env = module["rehearsal_environment"](18000, 15173, 19001, "reviewer", "token")
    assert "DATABASE_URL" not in env
    assert "S3_ENDPOINT_URL" not in env
    assert "COMPOSE_FILE" not in env
    assert env["TRUVEN_LLM_API_KEY"] == ""
    assert env["TRUVEN_API_PORT"] == "18000"
    assert env["TRUVEN_BIND_HOST"] == "127.0.0.1"


def test_readiness_retries_a_connection_closed_during_api_restart(monkeypatch):
    module = runpy.run_path(str(SCRIPT))
    run = module["Rehearsal"].__new__(module["Rehearsal"])
    calls = []

    def request(_path):
        calls.append(_path)
        if len(calls) == 1:
            raise ConnectionResetError("API restarting")
        return {}

    monkeypatch.setattr(run, "request", request)
    monkeypatch.setattr(module["time"], "sleep", lambda _: None)
    run.ready()
    assert calls == ["/ready", "/ready"]


@pytest.mark.parametrize("project", ["truven", "production", "truven-check-", "truven-check-../live"])
def test_cleanup_cannot_target_an_existing_application_project(project):
    module = runpy.run_path(str(SCRIPT))
    with pytest.raises(ValueError):
        module["compose_command"](project, "down", "--volumes")


def test_rehearsal_always_uses_example_config_and_its_own_project():
    module = runpy.run_path(str(SCRIPT))
    command = module["compose_command"]("truven-check-012345abcdef", "down", "--volumes")
    assert command[:2] == ["docker", "compose"]
    assert command[command.index("--env-file") + 1].endswith(".env.example")
    assert command[command.index("--project-name") + 1] == "truven-check-012345abcdef"


@pytest.mark.parametrize("subjects", [None, '{"test-token":"reviewer"}'])
def test_compose_forwards_review_auth_configuration_without_requiring_it(subjects):
    root = SCRIPT.parents[2]
    env = os.environ.copy()
    env.pop("TRUVEN_AUTH_TOKEN_SUBJECTS_JSON", None)
    if subjects:
        env["TRUVEN_AUTH_TOKEN_SUBJECTS_JSON"] = subjects
    output = subprocess.run(["docker", "compose", "--file", str(root / "docker-compose.yml"),
        "--env-file", str(root / ".env.example"), "config", "--format", "json"],
        env=env, capture_output=True, check=True)
    configured = json.loads(output.stdout)["services"]["api"]["environment"]
    assert "TRUVEN_AUTH_TOKEN_SUBJECTS_JSON" in configured
    assert json.loads(configured["TRUVEN_AUTH_TOKEN_SUBJECTS_JSON"]) == json.loads(subjects or "{}")
