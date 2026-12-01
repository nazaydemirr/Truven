import hashlib

import pytest

from app.worker.import_processing import ImportProcessingHandler, ProjectImportProcessingHandler
from app.worker.job_processing import DurableWorkerHandler
from app.services.storage import InMemoryObjectStorage


def test_project_import_worker_validates_durable_content_and_executes_scoped_job():
    content = b"date,revenue\n2026-10-01,100\n"
    storage = InMemoryObjectStorage()
    storage.put("raw/workspace/import/source.csv", content)
    record = type(
        "Record",
        (),
        {
            "storage_ref": "raw/workspace/import/source.csv",
            "filename": "source.csv",
            "byte_size": len(content),
            "sha256": hashlib.sha256(content).hexdigest(),
        },
    )()
    calls = []

    class Projects:
        def project_id_for_job(self, job_id):
            assert job_id == "job_project_import"
            return "project-1"

    handler = ProjectImportProcessingHandler(
        storage,
        Projects(),
        lambda job, project_id: record if job.workspace_id == "workspace" and project_id == "project-1" else None,
        lambda *args: calls.append(args),
        lambda *_: None,
    )
    job = type("Job", (), {"id": "job_project_import", "workspace_id": "workspace", "current_step": "import-uploaded"})()

    handler(job)

    assert calls == [("workspace", "project-1", "source.csv", content, record, job)]


def test_project_import_worker_rejects_content_that_no_longer_matches_the_saved_input():
    storage = InMemoryObjectStorage()
    storage.put("raw/workspace/import/source.csv", b"tampered")
    record = type(
        "Record",
        (),
        {"storage_ref": "raw/workspace/import/source.csv", "filename": "source.csv", "byte_size": 3, "sha256": "0" * 64},
    )()

    class Projects:
        def project_id_for_job(self, _job_id):
            return "project-1"

    handler = ProjectImportProcessingHandler(storage, Projects(), lambda *_: record, lambda *_: None, lambda *_: None)
    job = type("Job", (), {"id": "job_project_import", "workspace_id": "workspace", "current_step": "import-processing"})()

    try:
        handler(job)
        raise AssertionError("Tampered content must not be processed")
    except ValueError as exc:
        assert "does not match" in str(exc)


def test_project_import_worker_logs_failure_result_persistence_without_hiding_original_error(caplog):
    content = b"date,revenue\n2026-10-01,100\n"
    storage = InMemoryObjectStorage()
    storage.put("raw/workspace/import/source.csv", content)
    record = type(
        "Record",
        (),
        {
            "storage_ref": "raw/workspace/import/source.csv",
            "filename": "source.csv",
            "byte_size": len(content),
            "sha256": hashlib.sha256(content).hexdigest(),
        },
    )()

    class Projects:
        def project_id_for_job(self, _job_id):
            return "project-1"

    def fail_import(*_args):
        raise ValueError("source contains person@example.com")

    def fail_result_save(*_args):
        raise ConnectionError("storage secret endpoint")

    handler = ProjectImportProcessingHandler(storage, Projects(), lambda *_: record, fail_import, fail_result_save)
    job = type("Job", (), {"id": "job_project_import", "workspace_id": "workspace", "current_step": "import-processing"})()

    with caplog.at_level("WARNING", logger="truven.worker.imports"):
        with pytest.raises(ValueError, match="person@example.com"):
            handler(job)

    record = next(item for item in caplog.records if item.message == "import_result_persistence_failed")
    assert record.workspace_id == "workspace"
    assert record.job_id == "job_project_import"
    assert record.error_type == "ConnectionError"
    assert "person@example.com" not in caplog.text
    assert "storage secret endpoint" not in caplog.text


def test_import_worker_routes_legacy_and_project_import_steps_to_separate_handlers():
    calls = []
    handler = DurableWorkerHandler(
        {
            "import": lambda job: calls.append(("durable", job.id)),
            "import-validating": lambda job: calls.append(("project", job.id)),
        }
    )

    handler(type("Job", (), {"id": "job_durable", "current_step": "import"})())
    handler(type("Job", (), {"id": "job_project", "current_step": "import-validating"})())

    assert calls == [("durable", "job_durable"), ("project", "job_project")]


def test_import_processing_creates_a_clean_version_for_a_valid_ten_row_dataset():
    class Imports:
        def source_for_version(self, _version_id):
            return {"storage_ref": "raw/ws_1/small.csv", "workspace_id": "ws_1"}

        def update_parse_metadata(self, *_args):
            pass

        def persist_profile_and_quality(self, *_args):
            pass

    class Datasets:
        def get_version(self, _version_id):
            return type("Version", (), {"id": "raw_version_1", "dataset_id": "dataset_1"})()

        def find_clean_version(self, *_args):
            return None

        def create_clean_version(self, *args, **kwargs):
            self.created = (args, kwargs)

    rows = "\n".join("c{0},{0}".format(index) for index in range(1, 11))
    storage = InMemoryObjectStorage()
    storage.put("raw/ws_1/small.csv", ("customer_id,sales\n" + rows).encode("utf-8"))
    datasets = Datasets()

    ImportProcessingHandler(Imports(), storage, datasets)(type("Job", (), {"id": "job_small", "dataset_version_ids": ["raw_version_1"]})())

    assert storage.get("clean/ws_1/dataset_1/job_small.csv").decode("utf-8").count("\n") == 11
    assert datasets.created[0][3] == 10


def test_import_processing_reads_raw_object_and_persists_profile_and_quality_metadata():
    class Imports:
        def source_for_version(self, version_id):
            assert version_id == "version_1"
            return {"storage_ref": "raw/ws/sales.csv", "workspace_id": "ws_1"}

        def update_parse_metadata(self, version_id, metadata):
            assert version_id == "version_1"
            self.metadata = metadata

        def persist_profile_and_quality(self, version_id, profile, issues):
            self.persisted = (version_id, profile, issues)

    class Storage:
        def get(self, storage_ref):
            assert storage_ref == "raw/ws/sales.csv"
            raw_rows = "\n".join("c{0},{0}".format(index) for index in range(1, 101))
            return ("customer_id,sales\n" + raw_rows + "\nc100,100\n").encode("utf-8")

        def put(self, *_args):
            pass

    class Datasets:
        def get_version(self, version_id):
            assert version_id == "version_1"
            return type("Version", (), {"id": "version_1", "dataset_id": "dataset_1"})()

        def find_clean_version(self, *_args):
            return None

        def create_clean_version(self, *_args, **_kwargs):
            pass

    imports = Imports()
    handler = ImportProcessingHandler(imports, Storage(), Datasets())
    handler(type("Job", (), {"id": "job_1", "dataset_version_ids": ["version_1"]})())

    assert imports.metadata["profile"]["row_count"] == 101
    assert imports.metadata["quality_issues"][-1]["reason_code"] == "DUPLICATE_RECORD"
    assert imports.persisted[0] == "version_1"
    assert imports.persisted[1]["row_count"] == 101


def test_import_processing_keeps_a_small_tabular_source_without_failing_its_import():
    class Imports:
        def source_for_version(self, _version_id):
            return {"storage_ref": "raw/ws/sales.csv", "workspace_id": "ws_1"}

        def update_parse_metadata(self, _version_id, metadata):
            self.metadata = metadata

        def persist_profile_and_quality(self, *_args):
            pass

    class Datasets:
        def get_version(self, _version_id):
            return type("Version", (), {"id": "version_1", "dataset_id": "dataset_1"})()

        def find_clean_version(self, *_args):
            return None

        def create_clean_version(self, *_args, **_kwargs):
            raise AssertionError("Small sources must not create a clean version automatically")

    storage = InMemoryObjectStorage()
    storage.put("raw/ws/sales.csv", b"day,sales\n1,120\n")
    imports = Imports()

    ImportProcessingHandler(imports, storage, Datasets())(type("Job", (), {"id": "job_1", "dataset_version_ids": ["version_1"]})())

    assert imports.metadata["cleaning"] == {"state": "SKIPPED", "reason_code": "INSUFFICIENT_DATA"}


def test_image_import_marks_low_confidence_ocr_for_review(monkeypatch):
    class Imports:
        def source_for_version(self, _version_id):
            return {"storage_ref": "raw/ws/store.png", "workspace_id": "ws_1"}

        def update_parse_metadata(self, _version_id, metadata):
            self.metadata = metadata

    class Datasets:
        def get_version(self, _version_id):
            return type("Version", (), {"id": "version_1", "dataset_id": "dataset_1"})()

        def find_clean_version(self, *_args):
            return None

    monkeypatch.setattr(
        "app.worker.import_processing.extract_image_text",
        lambda _content: {"text": "Belirsiz", "confidence": 42.0, "width": 100, "height": 50},
    )
    storage = InMemoryObjectStorage()
    storage.put("raw/ws/store.png", b"image")
    imports = Imports()

    ImportProcessingHandler(imports, storage, Datasets())(type("Job", (), {"id": "job_1", "dataset_version_ids": ["version_1"]})())

    assert imports.metadata["review_required"] is True


def test_import_processing_creates_an_idempotent_clean_version_from_the_raw_artifact():
    class Imports:
        def source_for_version(self, version_id):
            assert version_id == "raw_version_1"
            return {"storage_ref": "raw/ws_1/sales.csv", "workspace_id": "ws_1"}

        def update_parse_metadata(self, *_args):
            pass

        def persist_profile_and_quality(self, *_args):
            pass

    class Datasets:
        def get_version(self, version_id):
            assert version_id == "raw_version_1"
            return type("Version", (), {"id": "raw_version_1", "dataset_id": "dataset_1"})()

        def find_clean_version(self, *_args):
            return None

        def create_clean_version(self, *args, **kwargs):
            self.created = (args, kwargs)

    storage = InMemoryObjectStorage()
    raw_rows = "\n".join("c{0},{0}".format(index) for index in range(1, 101))
    storage.put("raw/ws_1/sales.csv", ("customer_id,sales\n" + raw_rows + "\nc100,100\n").encode("utf-8"))
    datasets = Datasets()

    handler = ImportProcessingHandler(Imports(), storage, datasets)
    handler(type("Job", (), {"id": "job_1", "dataset_version_ids": ["raw_version_1"]})())

    assert storage.get("raw/ws_1/sales.csv").decode("utf-8").count("c100,100") == 2
    assert storage.get("clean/ws_1/dataset_1/job_1.csv").decode("utf-8").count("c100,100") == 1
    assert datasets.created == (
        ("dataset_1", "raw_version_1", "clean/ws_1/dataset_1/job_1.csv", 100, "cleaning.v1"),
        {"idempotency_key": "job_1:cleaning.v1"},
    )


def test_cleaning_normalizes_metric_format_without_mutating_the_raw_dataset():
    from app.services.data_engine import assess_quality, parse_csv, clean_dataset

    # Use a semicolon-delimited source so the comma is part of the value.
    raw = parse_csv(
        "sales.csv",
        b"id;sales\n1;1.234,50 TL\n2;250 TL\n3;250 TL\n4;250 TL\n5;250 TL\n6;250 TL\n7;250 TL\n8;250 TL\n9;250 TL\n10;250 TL\n",
        "ws_1",
    )
    assess_quality(raw)

    cleaned = clean_dataset(raw)

    assert raw.rows[0]["sales"] == "1.234,50 TL"
    assert cleaned.rows[0]["sales"] == "1234.5"
    assert cleaned.changes == [{"type": "metric_normalized", "count": 10, "reason_code": "METRIC_NORMALIZED"}]


def test_cleaning_normalizes_safe_dates_and_whitespace_without_imputing_missing_values():
    from app.services.data_engine import assess_quality, clean_dataset, parse_csv

    raw = parse_csv(
        "events.csv",
        b"id;tarih;not\n1; 01.08.2026 ;  tamamlandi  \n2;02/08/2026; \n3;2026-08-03;bekliyor\n4;04-08-2026;bekliyor\n5;2026/08/05;bekliyor\n6;06.08.2026;bekliyor\n7;07/08/2026;bekliyor\n8;2026-08-08;bekliyor\n9;09-08-2026;bekliyor\n10;2026/08/10;bekliyor\n",
        "ws_1",
    )
    assess_quality(raw)

    cleaned = clean_dataset(raw)

    assert raw.rows[0]["tarih"] == " 01.08.2026 "
    assert cleaned.rows[0]["tarih"] == "2026-08-01"
    assert cleaned.rows[0]["not"] == "tamamlandi"
    assert cleaned.rows[1]["not"] == ""
    assert {change["reason_code"] for change in cleaned.changes} == {"DATE_NORMALIZED", "WHITESPACE_NORMALIZED"}


def test_import_processing_does_not_rewrite_a_clean_artifact_when_the_job_is_retried():
    class Imports:
        def source_for_version(self, _version_id):
            return {"storage_ref": "raw/ws_1/sales.csv", "workspace_id": "ws_1"}

        def update_parse_metadata(self, *_args):
            pass

        def persist_profile_and_quality(self, *_args):
            pass

    class Datasets:
        def __init__(self):
            self.created = 0
            self.clean_version = None

        def get_version(self, _version_id):
            return type("Version", (), {"id": "raw_version_1", "dataset_id": "dataset_1"})()

        def find_clean_version(self, dataset_id, idempotency_key):
            assert (dataset_id, idempotency_key) == ("dataset_1", "job_1:cleaning.v1")
            return self.clean_version

        def create_clean_version(self, *_args, **_kwargs):
            self.created += 1
            self.clean_version = object()

    class CountingStorage(InMemoryObjectStorage):
        def __init__(self):
            super().__init__()
            self.clean_writes = 0

        def put(self, storage_ref, content):
            if storage_ref.startswith("clean/"):
                self.clean_writes += 1
            super().put(storage_ref, content)

    raw_rows = "\n".join("c{0},{0}".format(index) for index in range(1, 101))
    storage = CountingStorage()
    storage.put("raw/ws_1/sales.csv", ("customer_id,sales\n" + raw_rows + "\nc100,100\n").encode("utf-8"))
    datasets = Datasets()
    handler = ImportProcessingHandler(Imports(), storage, datasets)
    job = type("Job", (), {"id": "job_1", "dataset_version_ids": ["raw_version_1"]})()

    handler(job)
    handler(job)

    assert datasets.created == 1
    assert storage.clean_writes == 1
