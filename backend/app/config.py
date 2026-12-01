"""Typed runtime settings; production dependencies remain explicit."""
from dataclasses import dataclass
from os import getenv
from typing import Optional
from urllib.parse import urlsplit
import json


@dataclass(frozen=True)
class LLMSettings:
    provider: str
    api_key: Optional[str]
    base_url: str
    model: Optional[str]
    timeout_seconds: float
    max_output_tokens: int

    @property
    def enabled(self) -> bool:
        return self.provider == "nvidia" and bool(self.api_key and self.model)


@dataclass(frozen=True)
class Settings:
    environment: str
    cors_origins: list[str]
    max_file_bytes: int
    max_rows: int
    max_sheets: int
    database_provider: str
    database_url: Optional[str]
    queue_provider: str
    redis_url: Optional[str]
    object_storage_provider: str
    s3_endpoint_url: Optional[str]
    s3_bucket: Optional[str]
    s3_access_key: Optional[str]
    s3_secret_key: Optional[str]
    secret_provider: str
    auth_token_subjects: dict[str, str]
    llm: LLMSettings


def load_cors_origins() -> list[str]:
    message = "TRUVEN_CORS_ORIGINS_JSON must be a JSON list of explicit HTTP(S) origins."
    try:
        origins = json.loads(getenv("TRUVEN_CORS_ORIGINS_JSON", '["http://localhost:5173","http://127.0.0.1:5173"]'))
        if not isinstance(origins, list):
            raise ValueError()
        for origin in origins:
            if not isinstance(origin, str) or origin != origin.strip():
                raise ValueError()
            parsed = urlsplit(origin)
            if (parsed.scheme not in ("http", "https") or not parsed.hostname
                    or parsed.username is not None or parsed.password is not None
                    or parsed.path or parsed.query or parsed.fragment
                    or "*" in origin or parsed.port == 0):
                raise ValueError()
        return origins
    except (ValueError, TypeError):
        raise RuntimeError(message) from None


def load_settings() -> Settings:
    environment = getenv("TRUVEN_ENV", "development")
    token_subjects = json.loads(getenv("TRUVEN_AUTH_TOKEN_SUBJECTS_JSON", "{}"))
    if not isinstance(token_subjects, dict) or not all(isinstance(token, str) and isinstance(subject, str) for token, subject in token_subjects.items()):
        raise RuntimeError("TRUVEN_AUTH_TOKEN_SUBJECTS_JSON must be a JSON object mapping tokens to user IDs.")
    settings = Settings(
        environment=environment,
        cors_origins=load_cors_origins(),
        max_file_bytes=int(getenv("TRUVEN_MAX_FILE_BYTES", str(50 * 1024 * 1024))),
        max_rows=int(getenv("TRUVEN_MAX_ROWS", "1000000")),
        max_sheets=int(getenv("TRUVEN_MAX_SHEETS", "15")),
        database_provider=getenv("TRUVEN_DATABASE_PROVIDER", "postgresql"),
        database_url=getenv("DATABASE_URL"),
        queue_provider=getenv("TRUVEN_QUEUE_PROVIDER", "redis"),
        redis_url=getenv("REDIS_URL"),
        object_storage_provider=getenv("TRUVEN_OBJECT_STORAGE_PROVIDER", "s3-compatible"),
        s3_endpoint_url=getenv("S3_ENDPOINT_URL"),
        s3_bucket=getenv("S3_BUCKET"),
        s3_access_key=getenv("S3_ACCESS_KEY"),
        s3_secret_key=getenv("S3_SECRET_KEY"),
        secret_provider=getenv("TRUVEN_SECRET_PROVIDER", "environment"),
        auth_token_subjects=token_subjects,
        llm=LLMSettings(
            provider=getenv("TRUVEN_LLM_PROVIDER", "nvidia"),
            api_key=getenv("TRUVEN_LLM_API_KEY"),
            base_url=getenv("TRUVEN_LLM_BASE_URL", "https://integrate.api.nvidia.com/v1").rstrip("/"),
            model=getenv("TRUVEN_LLM_MODEL"),
            timeout_seconds=float(getenv("TRUVEN_LLM_TIMEOUT_SECONDS", "45")),
            max_output_tokens=int(getenv("TRUVEN_LLM_MAX_OUTPUT_TOKENS", "900")),
        ),
    )
    if environment == "production" and not all((settings.database_url, settings.redis_url, settings.s3_bucket)):
        raise RuntimeError("Production requires DATABASE_URL, REDIS_URL, and S3_BUCKET.")
    return settings
