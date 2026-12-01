from app.config import load_settings


def test_llm_stays_disabled_when_nvidia_credentials_are_missing(monkeypatch):
    monkeypatch.delenv("TRUVEN_LLM_API_KEY", raising=False)
    monkeypatch.delenv("TRUVEN_LLM_MODEL", raising=False)

    settings = load_settings()

    assert settings.llm.enabled is False
    assert settings.llm.provider == "nvidia"


def test_llm_uses_nvidia_environment_contract_when_credentials_are_set(monkeypatch):
    monkeypatch.setenv("TRUVEN_LLM_API_KEY", "test-only-key")
    monkeypatch.setenv("TRUVEN_LLM_MODEL", "meta/llama-3.1-8b-instruct")

    settings = load_settings()

    assert settings.llm.enabled is True
    assert settings.llm.base_url == "https://integrate.api.nvidia.com/v1"
    assert settings.llm.timeout_seconds == 45.0
