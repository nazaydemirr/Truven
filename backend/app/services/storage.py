from typing import Dict, Optional, Protocol

from app.config import Settings


class ObjectStorage(Protocol):
    def is_ready(self) -> bool:
        ...

    def put(self, storage_ref: str, content: bytes) -> None:
        ...

    def get(self, storage_ref: str) -> bytes:
        ...


class InMemoryObjectStorage:
    """Storage contract used locally; S3-compatible implementation is wired with deployment settings."""

    def __init__(self):
        self._objects: Dict[str, bytes] = {}

    def is_ready(self) -> bool:
        return True

    def put(self, storage_ref: str, content: bytes) -> None:
        self._objects[storage_ref] = bytes(content)

    def get(self, storage_ref: str) -> bytes:
        return self._objects[storage_ref]


class S3CompatibleObjectStorage:
    """S3 API adapter used by MinIO locally and compatible providers after deployment."""

    def __init__(self, endpoint_url: str, bucket: str, access_key: str, secret_key: str, client=None):
        self.endpoint_url = endpoint_url
        self.bucket = bucket
        self._access_key = access_key
        self._secret_key = secret_key
        self._client = client
        self._bucket_ready = False

    def _get_client(self):
        if self._client is None:
            import boto3
            from botocore.config import Config

            self._client = boto3.client(
                "s3",
                endpoint_url=self.endpoint_url,
                aws_access_key_id=self._access_key,
                aws_secret_access_key=self._secret_key,
                config=Config(
                    connect_timeout=2,
                    read_timeout=2,
                    retries={"max_attempts": 0},
                ),
            )
        return self._client

    def _ensure_bucket(self) -> None:
        if self._bucket_ready:
            return
        client = self._get_client()
        try:
            client.head_bucket(Bucket=self.bucket)
        except Exception:
            client.create_bucket(Bucket=self.bucket)
        self._bucket_ready = True

    def is_ready(self) -> bool:
        self._ensure_bucket()
        self._get_client().head_bucket(Bucket=self.bucket)
        return True

    def put(self, storage_ref: str, content: bytes) -> None:
        self._ensure_bucket()
        self._get_client().put_object(Bucket=self.bucket, Key=storage_ref, Body=bytes(content))

    def get(self, storage_ref: str) -> bytes:
        self._ensure_bucket()
        return self._get_client().get_object(Bucket=self.bucket, Key=storage_ref)["Body"].read()


def build_object_storage(settings: Settings) -> ObjectStorage:
    """Select runtime storage without coupling API routes to MinIO, Railway or AWS SDK setup."""
    if all((settings.s3_endpoint_url, settings.s3_bucket, settings.s3_access_key, settings.s3_secret_key)):
        return S3CompatibleObjectStorage(
            settings.s3_endpoint_url,
            settings.s3_bucket,
            settings.s3_access_key,
            settings.s3_secret_key,
        )
    return InMemoryObjectStorage()
