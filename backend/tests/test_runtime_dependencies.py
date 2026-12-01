import re
from pathlib import Path


def service_definition(compose: str, service: str) -> str:
    match = re.search(
        rf"(?ms)^  {service}:\n(?P<definition>.*?)(?=^  [a-zA-Z0-9_-]+:\n|\Z)",
        compose,
    )
    assert match is not None, service
    return match.group("definition")


def test_container_runtime_requirements_include_the_analysis_query_engine():
    requirements = Path("requirements.txt").read_text(encoding="utf-8")

    assert any(line.startswith("duckdb") for line in requirements.splitlines())


def test_container_test_runtime_dependencies_are_pinned():
    runtime_requirements = Path("requirements.txt").read_text(encoding="utf-8").splitlines()
    test_requirements = Path("backend/requirements-test.txt").read_text(encoding="utf-8").splitlines()

    assert "pytest==8.3.4" in test_requirements
    assert "pytest-asyncio==1.2.0" in test_requirements
    assert "pytest==8.3.4" not in runtime_requirements
    assert "pytest-asyncio==1.2.0" not in runtime_requirements
    assert "anyio==4.12.1" in runtime_requirements


def test_backend_image_separates_runtime_and_test_content():
    dockerfile = Path("backend/Dockerfile").read_text(encoding="utf-8")
    compose = Path("docker-compose.yml").read_text(encoding="utf-8")

    assert "FROM runtime-base AS test" in dockerfile
    assert "FROM runtime-base AS runtime" in dockerfile
    runtime_base, remaining_stages = dockerfile.split("FROM runtime-base AS test", maxsplit=1)
    test_stage, runtime_stage = remaining_stages.split("FROM runtime-base AS runtime", maxsplit=1)

    assert "COPY backend/app /app/app" in runtime_base
    assert "COPY backend/migrations /app/migrations" in runtime_base
    assert "COPY backend /app" not in runtime_base
    assert "COPY backend/tests /app/tests" in test_stage
    assert "COPY backend/pyproject.toml /app/pyproject.toml" in test_stage
    assert "COPY docs /app/docs" in test_stage
    assert "COPY infra /app/infra" in test_stage
    assert (
        "COPY frontend/src/features/jobs/jobStageLabels.json "
        "/frontend/src/features/jobs/jobStageLabels.json"
    ) in test_stage
    assert (
        "COPY frontend/src/features/jobs/jobFailureMessages.json "
        "/frontend/src/features/jobs/jobFailureMessages.json"
    ) in test_stage
    assert "COPY " not in runtime_stage
    assert "target: test" in compose


def test_docker_build_context_excludes_secrets_and_generated_content():
    ignored = {
        line.strip()
        for line in Path(".dockerignore").read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    }

    assert {".env", ".env.*", "**/.env", "**/.env.*"} <= ignored
    assert {
        ".git",
        "frontend/node_modules",
        "frontend/dist",
        "backend/app/graphify-out",
        "test-artifacts",
        "tmp",
    } <= ignored
    assert "backend" not in ignored
    assert "frontend" not in ignored


def test_backend_runtime_uses_a_dedicated_non_root_user():
    dockerfile = Path("backend/Dockerfile").read_text(encoding="utf-8")
    runtime_base, remaining_stages = dockerfile.split("FROM runtime-base AS test", maxsplit=1)
    test_stage, runtime_stage = remaining_stages.split("FROM runtime-base AS runtime", maxsplit=1)

    assert "groupadd --gid 10001 truven" in runtime_base
    assert "useradd --uid 10001 --gid 10001" in runtime_base
    assert "USER " not in test_stage
    assert "USER 10001:10001" in runtime_stage


def test_backend_runtime_services_are_hardened():
    compose = Path("docker-compose.yml").read_text(encoding="utf-8")
    definitions = {}

    for service in ("migrate", "api", "worker"):
        definition = service_definition(compose, service)
        definitions[service] = definition
        assert "cap_drop:\n      - ALL" in definition, service
        assert "init: true" in definition, service
        assert "pids_limit: ${TRUVEN_BACKEND_PIDS_LIMIT:-256}" in definition, service
        assert "read_only: true" in definition, service
        assert "security_opt:\n      - no-new-privileges:true" in definition, service
        assert "tmpfs:\n      - /tmp:rw,noexec,nosuid,nodev" in definition, service

    assert "stop_grace_period: 2m" in definitions["worker"]
    assert "restart: unless-stopped" in definitions["worker"]
    assert "restart: unless-stopped" in definitions["api"]
    assert "restart:" not in definitions["migrate"]
    assert "restart:" not in service_definition(compose, "db-test")


def test_worker_healthcheck_covers_loop_progress_and_runtime_dependencies():
    compose = Path("docker-compose.yml").read_text(encoding="utf-8")
    environment = Path(".env.example").read_text(encoding="utf-8")
    worker = service_definition(compose, "worker")

    assert 'test: ["CMD", "python", "-m", "app.worker.health"]' in worker
    assert "TRUVEN_WORKER_HEALTH_PATH: ${TRUVEN_WORKER_HEALTH_PATH:-/tmp/truven-worker-ready}" in worker
    assert "TRUVEN_WORKER_HEALTH_MAX_AGE_SECONDS: ${TRUVEN_WORKER_HEALTH_MAX_AGE_SECONDS:-75}" in worker
    assert "start_period: 20s" in worker
    assert "TRUVEN_WORKER_HEALTH_PATH=/tmp/truven-worker-ready" in environment
    assert "TRUVEN_WORKER_HEALTH_MAX_AGE_SECONDS=75" in environment


def test_local_published_ports_default_to_loopback():
    compose = Path("docker-compose.yml").read_text(encoding="utf-8")
    environment = Path(".env.example").read_text(encoding="utf-8")

    assert "TRUVEN_BIND_HOST=127.0.0.1" in environment
    assert "TRUVEN_API_PORT=8000" in environment
    assert "TRUVEN_WEB_PORT=5173" in environment
    assert "TRUVEN_MINIO_CONSOLE_PORT=9001" in environment
    assert compose.count("${TRUVEN_BIND_HOST:-127.0.0.1}:") == 3
    assert '"9001:9001"' not in compose
    assert '"8000:8000"' not in compose
    assert '"5173:80"' not in compose


def test_web_is_network_isolated_from_data_services():
    compose = Path("docker-compose.yml").read_text(encoding="utf-8")
    web = service_definition(compose, "web")
    api = service_definition(compose, "api")

    assert "networks:\n      - edge" in web
    assert "backend" not in web
    assert "networks:\n      - edge\n      - backend" in api
    for service in ("postgres", "redis", "minio", "migrate", "worker"):
        definition = service_definition(compose, service)
        assert "networks:\n      - backend" in definition, service
        assert "- edge" not in definition, service

    assert "\nnetworks:\n  edge:\n  backend:\n" in compose


def test_durable_data_services_restart_after_process_exit():
    compose = Path("docker-compose.yml").read_text(encoding="utf-8")

    for service in ("postgres", "redis", "minio"):
        assert "restart: unless-stopped" in service_definition(compose, service), service


def test_stateless_web_restarts_after_process_exit():
    compose = Path("docker-compose.yml").read_text(encoding="utf-8")

    assert "restart: unless-stopped" in service_definition(compose, "web")
