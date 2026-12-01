from types import SimpleNamespace

from fastapi.testclient import TestClient

import app.main as main_module


client = TestClient(main_module.app)


def test_readiness_endpoint_reports_service_identity(monkeypatch):
    monkeypatch.setattr(main_module, "PERSISTENT_COMPANY_PROJECTS", None)
    monkeypatch.setattr(main_module, "PERSISTENT_JOB_QUEUE", None)
    monkeypatch.setattr(main_module, "OBJECT_STORAGE", SimpleNamespace(is_ready=lambda: True))

    response = client.get("/ready")

    assert response.status_code == 200
    assert response.json() == {"status": "ready", "service": "truven-api"}


def test_readiness_checks_the_persistent_database(monkeypatch):
    engine = object()
    monkeypatch.setattr(main_module, "PERSISTENT_COMPANY_PROJECTS", SimpleNamespace(engine=engine))
    monkeypatch.setattr(main_module, "PERSISTENT_JOB_QUEUE", None)
    monkeypatch.setattr(main_module, "OBJECT_STORAGE", SimpleNamespace(is_ready=lambda: True))
    monkeypatch.setattr(main_module, "database_is_ready", lambda candidate: candidate is engine)

    response = client.get("/ready")

    assert response.status_code == 200
    assert response.json() == {"status": "ready", "service": "truven-api"}


def test_readiness_fails_closed_without_exposing_database_errors(monkeypatch):
    engine = object()
    monkeypatch.setattr(main_module, "PERSISTENT_COMPANY_PROJECTS", SimpleNamespace(engine=engine))
    monkeypatch.setattr(main_module, "PERSISTENT_JOB_QUEUE", None)
    monkeypatch.setattr(main_module, "OBJECT_STORAGE", SimpleNamespace(is_ready=lambda: True))

    def unavailable(_engine):
        raise ConnectionError("postgresql://user:secret@internal")

    monkeypatch.setattr(main_module, "database_is_ready", unavailable)

    response = client.get("/ready")

    assert response.status_code == 503
    assert response.json() == {"status": "not_ready", "service": "truven-api"}
    assert "secret" not in response.text


def test_readiness_checks_the_persistent_queue(monkeypatch):
    queue = SimpleNamespace(is_ready=lambda: True)
    monkeypatch.setattr(main_module, "PERSISTENT_COMPANY_PROJECTS", None)
    monkeypatch.setattr(main_module, "PERSISTENT_JOB_QUEUE", queue)
    monkeypatch.setattr(main_module, "OBJECT_STORAGE", SimpleNamespace(is_ready=lambda: True))

    response = client.get("/ready")

    assert response.status_code == 200
    assert response.json() == {"status": "ready", "service": "truven-api"}


def test_readiness_fails_closed_without_exposing_queue_errors(monkeypatch):
    def unavailable():
        raise ConnectionError("redis://user:secret@internal")

    monkeypatch.setattr(main_module, "PERSISTENT_COMPANY_PROJECTS", None)
    monkeypatch.setattr(main_module, "PERSISTENT_JOB_QUEUE", SimpleNamespace(is_ready=unavailable))
    monkeypatch.setattr(main_module, "OBJECT_STORAGE", SimpleNamespace(is_ready=lambda: True))

    response = client.get("/ready")

    assert response.status_code == 503
    assert response.json() == {"status": "not_ready", "service": "truven-api"}
    assert "secret" not in response.text


def test_readiness_checks_object_storage(monkeypatch):
    monkeypatch.setattr(main_module, "PERSISTENT_COMPANY_PROJECTS", None)
    monkeypatch.setattr(main_module, "PERSISTENT_JOB_QUEUE", None)
    monkeypatch.setattr(main_module, "OBJECT_STORAGE", SimpleNamespace(is_ready=lambda: True))

    response = client.get("/ready")

    assert response.status_code == 200
    assert response.json() == {"status": "ready", "service": "truven-api"}


def test_readiness_fails_closed_without_exposing_object_storage_errors(monkeypatch):
    def unavailable():
        raise ConnectionError("http://access:secret@minio:9000")

    monkeypatch.setattr(main_module, "PERSISTENT_COMPANY_PROJECTS", None)
    monkeypatch.setattr(main_module, "PERSISTENT_JOB_QUEUE", None)
    monkeypatch.setattr(main_module, "OBJECT_STORAGE", SimpleNamespace(is_ready=unavailable))

    response = client.get("/ready")

    assert response.status_code == 503
    assert response.json() == {"status": "not_ready", "service": "truven-api"}
    assert "secret" not in response.text
