from app.config import load_settings
from app.providers import EnvironmentSecretProvider, build_runtime_provider_config


def test_local_runtime_uses_explicit_compose_provider_defaults(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql://truven:local@postgres:5432/truven")
    monkeypatch.setenv("REDIS_URL", "redis://redis:6379/0")
    monkeypatch.setenv("S3_ENDPOINT_URL", "http://minio:9000")
    monkeypatch.setenv("S3_BUCKET", "truven-local")
    monkeypatch.setenv("S3_ACCESS_KEY", "truven-local")
    monkeypatch.setenv("S3_SECRET_KEY", "local-only")

    runtime = build_runtime_provider_config(load_settings())

    assert runtime.database.provider == "postgresql"
    assert runtime.queue.provider == "redis"
    assert runtime.object_storage.provider == "s3-compatible"
    assert runtime.object_storage.endpoint_url == "http://minio:9000"
    assert runtime.secrets.provider == "environment"


def test_runtime_provider_names_can_change_without_changing_connection_contract(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql://user:pass@host:5432/truven")
    monkeypatch.setenv("REDIS_URL", "redis://host:6379/0")
    monkeypatch.setenv("S3_BUCKET", "truven")
    monkeypatch.setenv("S3_ACCESS_KEY", "access")
    monkeypatch.setenv("S3_SECRET_KEY", "secret")
    monkeypatch.setenv("TRUVEN_DATABASE_PROVIDER", "postgresql")
    monkeypatch.setenv("TRUVEN_QUEUE_PROVIDER", "redis")
    monkeypatch.setenv("TRUVEN_OBJECT_STORAGE_PROVIDER", "s3-compatible")
    monkeypatch.setenv("TRUVEN_SECRET_PROVIDER", "environment")

    runtime = build_runtime_provider_config(load_settings())

    assert runtime.database.url.startswith("postgresql://")
    assert runtime.queue.url.startswith("redis://")
    assert runtime.object_storage.bucket == "truven"


def test_environment_secret_provider_reads_only_named_environment_values(monkeypatch):
    monkeypatch.setenv("TRUVEN_TEST_SECRET", "value-from-environment")

    provider = EnvironmentSecretProvider()

    assert provider.get("TRUVEN_TEST_SECRET") == "value-from-environment"
    assert provider.get("MISSING_SECRET") is None
