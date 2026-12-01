from pathlib import Path
import pytest


def test_deployment_runbook_contains_required_release_safety_sections():
    runbook = Path("infra/runbooks/DEPLOYMENT.md").read_text(encoding="utf-8")

    for heading in ("Secret Yönetimi", "Migration", "Backup ve Restore", "Rollback", "Staging Doğrulaması"):
        assert heading in runbook


def test_railway_runbook_preserves_separate_services_and_environment_contracts():
    runbook = Path("infra/runbooks/RAILWAY.md").read_text(encoding="utf-8")

    for item in ("API", "worker", "PostgreSQL", "Redis", "S3_ENDPOINT_URL", "TRUVEN_SECRET_PROVIDER"):
        assert item in runbook
    assert "ücretli kaynak oluşturmaz" in runbook


def test_frontend_dockerfile_builds_static_artifact_without_vite_dev_server():
    dockerfile_path = Path("frontend/Dockerfile")
    if not dockerfile_path.exists():
        pytest.skip("Frontend source checkout is intentionally absent from the API runtime image")
    dockerfile = dockerfile_path.read_text(encoding="utf-8")

    assert "RUN npm run build" in dockerfile
    assert "FROM nginx:1.27-alpine" in dockerfile
    assert "npm run dev" not in dockerfile


def test_railway_runbook_requires_static_web_and_private_worker():
    runbook = Path("infra/runbooks/RAILWAY.md").read_text(encoding="utf-8")

    assert "VITE_API_ORIGIN" in runbook
    assert "Nginx" in runbook
    assert "worker'a public HTTP endpoint vermeyin" in runbook
    assert "python -m app.migrate" in runbook


def test_release_gate_mentions_the_static_web_image_smoke_check():
    gate = Path("docs/RELEASE_GATE.md").read_text(encoding="utf-8")

    assert "frontend/Dockerfile" in gate
    assert "VITE_API_ORIGIN" in gate
