"""Deterministic worker handler for raw CSV import metadata and clean versions."""
import csv
import hashlib
import io
import logging
from pathlib import Path

from app.services.data_engine import assess_quality, clean_dataset, parse_csv, profile_dataset
from app.parsers.pdf_parser import extract_pdf_text
from app.parsers.image_parser import extract_image_text
from app.core.errors import ErrorCode, TruvenError


PROJECT_IMPORT_STEPS = {"import-uploaded", "import-validating", "import-processing"}
LOGGER = logging.getLogger("truven.worker.imports")


class ImportProcessingHandler:
    def __init__(self, imports, storage, datasets):
        self._imports = imports
        self._storage = storage
        self._datasets = datasets

    def __call__(self, job) -> None:
        for version_id in job.dataset_version_ids:
            raw_version = self._datasets.get_version(version_id)
            idempotency_key = "{0}:cleaning.v1".format(job.id)
            if self._datasets.find_clean_version(raw_version.dataset_id, idempotency_key):
                continue
            source = self._imports.source_for_version(version_id)
            content = self._storage.get(source["storage_ref"])
            if Path(source["storage_ref"]).suffix.lower() == ".pdf":
                blocks = extract_pdf_text(content)
                self._imports.update_parse_metadata(version_id, {"source_type": "pdf", "pages": len(blocks), "text_blocks": blocks})
                continue
            if Path(source["storage_ref"]).suffix.lower() in {".png", ".jpg", ".jpeg"}:
                extracted = extract_image_text(content)
                self._imports.update_parse_metadata(
                    version_id,
                    {"source_type": "image", **extracted, "review_required": extracted["confidence"] < 70},
                )
                continue
            dataset = parse_csv(Path(source["storage_ref"]).name, content, source["workspace_id"])
            assess_quality(dataset)
            profile = profile_dataset(dataset)
            metadata = {"profile": profile, "quality_issues": dataset.quality_issues}
            self._imports.persist_profile_and_quality(version_id, profile, dataset.quality_issues)
            try:
                cleaned = clean_dataset(dataset)
            except TruvenError as exc:
                if exc.code is not ErrorCode.INSUFFICIENT_DATA:
                    raise
                metadata["cleaning"] = {"state": "SKIPPED", "reason_code": ErrorCode.INSUFFICIENT_DATA.value}
                self._imports.update_parse_metadata(version_id, metadata)
                continue
            metadata["cleaning"] = {
                "state": "COMPLETED",
                "raw_row_count": len(dataset.rows),
                "clean_row_count": len(cleaned.rows),
                "changes": cleaned.changes,
            }
            self._imports.update_parse_metadata(version_id, metadata)
            clean_storage_ref = "clean/{0}/{1}/{2}.csv".format(source["workspace_id"], raw_version.dataset_id, job.id)
            self._storage.put(clean_storage_ref, _serialize_csv(cleaned.columns, cleaned.rows))
            self._datasets.create_clean_version(
                raw_version.dataset_id,
                raw_version.id,
                clean_storage_ref,
                len(cleaned.rows),
                "cleaning.v1",
                idempotency_key=idempotency_key,
            )


class ProjectImportProcessingHandler:
    def __init__(self, storage, project_jobs, resolve_record, execute_import, save_result):
        self._storage = storage
        self._project_jobs = project_jobs
        self._resolve_record = resolve_record
        self._execute_import = execute_import
        self._save_result = save_result

    def __call__(self, job) -> None:
        project_id = self._project_jobs.project_id_for_job(job.id)
        record = self._resolve_record(job, project_id)
        if record is None:
            raise ValueError("Project import input is missing or invalid")
        content = self._storage.get(record.storage_ref)
        if len(content) != record.byte_size or hashlib.sha256(content).hexdigest() != record.sha256:
            raise ValueError("Project import content does not match its durable input")
        try:
            self._execute_import(job.workspace_id, project_id, record.filename, content, record, job)
        except Exception as exc:
            try:
                self._save_result(job.workspace_id, job.id, {"error": str(exc) or "İçe aktarma tamamlanamadı."})
            except Exception as persistence_error:
                LOGGER.warning(
                    "import_result_persistence_failed",
                    extra={
                        "workspace_id": job.workspace_id,
                        "job_id": job.id,
                        "error_type": type(persistence_error).__name__,
                    },
                )
            raise


def _serialize_csv(columns, rows) -> bytes:
    output = io.StringIO(newline="")
    writer = csv.DictWriter(output, fieldnames=columns)
    writer.writeheader()
    writer.writerows(rows)
    return output.getvalue().encode("utf-8")
