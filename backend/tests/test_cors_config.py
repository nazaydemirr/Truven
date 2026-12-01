import json

import pytest

from app.config import load_settings


def test_cors_defaults_allow_only_local_web_origins(monkeypatch):
    monkeypatch.delenv("TRUVEN_CORS_ORIGINS_JSON", raising=False)
    assert load_settings().cors_origins == ["http://localhost:5173", "http://127.0.0.1:5173"]


def test_cors_origins_can_be_configured_for_separate_web_and_api_hosts(monkeypatch):
    origins = ["https://web.staging.example", "https://app.example"]
    monkeypatch.setenv("TRUVEN_CORS_ORIGINS_JSON", json.dumps(origins))
    assert load_settings().cors_origins == origins


@pytest.mark.parametrize("value", [
    "not-json", '"https://app.example"', '[123]', '["*"]', '["null"]',
    '["https://user:secret@app.example"]', '["https://app.example/path"]',
    '["https://app.example?token=secret"]', '["https://app.example#fragment"]',
    '["https://app.example:invalid"]', '["file:///tmp/index.html"]',
])
def test_invalid_cors_configuration_fails_closed_without_echoing_input(monkeypatch, value):
    monkeypatch.setenv("TRUVEN_CORS_ORIGINS_JSON", value)
    with pytest.raises(RuntimeError, match="TRUVEN_CORS_ORIGINS_JSON") as error:
        load_settings()
    assert "secret" not in str(error.value)


def test_cors_can_be_disabled_for_same_origin_deployments(monkeypatch):
    monkeypatch.setenv("TRUVEN_CORS_ORIGINS_JSON", "[]")
    assert load_settings().cors_origins == []
