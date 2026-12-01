"""Runtime dependency contracts shared by local Compose and future cloud deploys."""
from dataclasses import dataclass
from os import getenv
from typing import Optional, Protocol

from app.config import Settings


class SecretProvider(Protocol):
    """Resolves a named secret without exposing a provider-specific SDK to callers."""

    def get(self, name: str) -> Optional[str]:
        ...


class EnvironmentSecretProvider:
    """Local-only secret provider; deployment platforms inject the same names as env vars."""

    def get(self, name: str) -> Optional[str]:
        return getenv(name)


@dataclass(frozen=True)
class DatabaseProviderConfig:
    provider: str
    url: str


@dataclass(frozen=True)
class QueueProviderConfig:
    provider: str
    url: str


@dataclass(frozen=True)
class ObjectStorageProviderConfig:
    provider: str
    bucket: str
    endpoint_url: Optional[str]
    access_key: str
    secret_key: str


@dataclass(frozen=True)
class SecretProviderConfig:
    provider: str


@dataclass(frozen=True)
class RuntimeProviderConfig:
    database: DatabaseProviderConfig
    queue: QueueProviderConfig
    object_storage: ObjectStorageProviderConfig
    secrets: SecretProviderConfig


def _required(value: Optional[str], name: str) -> str:
    if not value:
        raise RuntimeError("{0} must be set for the selected runtime provider.".format(name))
    return value


def build_runtime_provider_config(settings: Settings) -> RuntimeProviderConfig:
    """Validate provider-neutral URLs and credentials without provisioning any cloud service."""
    if settings.database_provider != "postgresql":
        raise RuntimeError("Unsupported database provider: {0}".format(settings.database_provider))
    if settings.queue_provider != "redis":
        raise RuntimeError("Unsupported queue provider: {0}".format(settings.queue_provider))
    if settings.object_storage_provider != "s3-compatible":
        raise RuntimeError("Unsupported object storage provider: {0}".format(settings.object_storage_provider))
    if settings.secret_provider != "environment":
        raise RuntimeError("Unsupported secret provider: {0}".format(settings.secret_provider))

    return RuntimeProviderConfig(
        database=DatabaseProviderConfig(settings.database_provider, _required(settings.database_url, "DATABASE_URL")),
        queue=QueueProviderConfig(settings.queue_provider, _required(settings.redis_url, "REDIS_URL")),
        object_storage=ObjectStorageProviderConfig(
            settings.object_storage_provider,
            _required(settings.s3_bucket, "S3_BUCKET"),
            settings.s3_endpoint_url,
            _required(settings.s3_access_key, "S3_ACCESS_KEY"),
            _required(settings.s3_secret_key, "S3_SECRET_KEY"),
        ),
        secrets=SecretProviderConfig(settings.secret_provider),
    )
