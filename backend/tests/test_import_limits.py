import pytest

from app.core.errors import ErrorCode, TruvenError
from app.services.imports import create_import_record, validate_upload
from os import getenv

import pytest

from app.config import load_settings
from app.services.storage import InMemoryObjectStorage, S3CompatibleObjectStorage, build_object_storage


class FakeS3Client:
    def __init__(self):
        self.bucket_exists = False
        self.head_calls = 0
        self.create_calls = 0

    def head_bucket(self, *, Bucket):
        self.head_calls += 1
        if not self.bucket_exists:
            raise ConnectionError("bucket unavailable")
        return {"Bucket": Bucket}

    def create_bucket(self, *, Bucket):
        self.create_calls += 1
        self.bucket_exists = True
        return {"Bucket": Bucket}


def test_upload_metadata_contains_sha256_size_and_safe_source_reference():
    record = create_import_record("sales.csv", b"id,sales\n1,20\n", "ws_1")

    assert record.workspace_id == "ws_1"
    assert record.byte_size == len(b"id,sales\n1,20\n")
    assert len(record.sha256) == 64
    assert record.storage_ref.startswith("raw/ws_1/")


def test_macro_file_is_rejected_before_storage():
    with pytest.raises(TruvenError) as error:
        validate_upload("unsafe.xlsm", b"macro")

    assert error.value.code is ErrorCode.MACRO_FILE_UNSUPPORTED


def test_json_source_is_accepted_before_storage():
    validate_upload("sales.json", b'[{"day": 1, "sales": 120}]')


def test_object_storage_reads_only_the_saved_raw_object():
    storage = InMemoryObjectStorage()
    record = create_import_record("sales.csv", b"id,sales\n1,20\n", "ws_1")

    storage.put(record.storage_ref, b"id,sales\n1,20\n")

    assert storage.get(record.storage_ref) == b"id,sales\n1,20\n"


def test_object_storage_factory_selects_s3_compatible_adapter_when_runtime_is_configured(monkeypatch):
    monkeypatch.setenv("S3_ENDPOINT_URL", "http://minio:9000")
    monkeypatch.setenv("S3_BUCKET", "truven-local")
    monkeypatch.setenv("S3_ACCESS_KEY", "access")
    monkeypatch.setenv("S3_SECRET_KEY", "secret")

    storage = build_object_storage(load_settings())

    assert isinstance(storage, S3CompatibleObjectStorage)
    assert storage.bucket == "truven-local"


def test_object_storage_factory_keeps_in_memory_adapter_without_runtime_credentials(monkeypatch):
    for name in ("S3_ENDPOINT_URL", "S3_BUCKET", "S3_ACCESS_KEY", "S3_SECRET_KEY"):
        monkeypatch.delenv(name, raising=False)

    assert isinstance(build_object_storage(load_settings()), InMemoryObjectStorage)


def test_s3_compatible_storage_readiness_prepares_and_verifies_the_bucket():
    client = FakeS3Client()
    storage = S3CompatibleObjectStorage(
        "http://minio:9000",
        "truven-local",
        "access",
        "secret",
        client=client,
    )

    assert storage.is_ready() is True
    assert client.create_calls == 1
    assert client.head_calls == 2


@pytest.mark.skipif(not getenv("S3_ENDPOINT_URL"), reason="Requires local S3-compatible object storage")
def test_s3_compatible_storage_persists_raw_content_in_minio():
    storage = S3CompatibleObjectStorage(
        getenv("S3_ENDPOINT_URL"),
        getenv("S3_BUCKET"),
        getenv("S3_ACCESS_KEY"),
        getenv("S3_SECRET_KEY"),
    )

    storage.put("raw/ws_local/integration.csv", b"id,sales\n1,20\n")

    assert storage.get("raw/ws_local/integration.csv") == b"id,sales\n1,20\n"
