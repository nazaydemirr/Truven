import csv
from io import StringIO
from typing import Optional

from app.models.datasets import DatasetVersion
from app.models.exports import ExportRepository, ExportRecord
from app.services.exports import export_clean_csv, export_clean_xlsx
from app.services.storage import ObjectStorage


def persist_export_artifact(
    exports: ExportRepository,
    storage: ObjectStorage,
    workspace_id: str,
    project_id: str,
    name: str,
    export_type: str,
    content: bytes,
    storage_ref: Optional[str] = None,
) -> ExportRecord:
    artifact_ref = storage_ref or f"exports/{workspace_id}/{project_id}/{name}.{export_type.lower()}"
    if storage_ref is not None:
        existing = exports.find_for_storage_ref(workspace_id, project_id, artifact_ref)
        if existing is not None:
            return existing
    storage.put(artifact_ref, content)
    return exports.create(workspace_id, project_id, name, export_type, "COMPLETED", artifact_ref)


def persist_clean_version_export(
    exports: ExportRepository,
    storage: ObjectStorage,
    workspace_id: str,
    project_id: str,
    name: str,
    export_type: str,
    clean_version: DatasetVersion,
    metadata: Optional[dict] = None,
    transformations: Optional[dict] = None,
    dataset_name: str = "",
    storage_ref: Optional[str] = None,
) -> ExportRecord:
    if not clean_version.parent_version_id or clean_version.operation_id != "cleaning.v1":
        raise ValueError("Yalnızca doğrulanmış clean dataset version export edilebilir.")
    rows = list(csv.DictReader(StringIO(storage.get(clean_version.storage_ref).decode("utf-8-sig"))))
    dataset_version = {"version_type": "CLEAN", "rows": rows}
    if export_type == "CSV":
        content = export_clean_csv(dataset_version)
    elif export_type == "XLSX":
        content = export_clean_xlsx(dataset_version, metadata=metadata, transformations=transformations, dataset_name=dataset_name)
    else:
        raise ValueError("Clean dataset export type CSV veya XLSX olmalıdır.")
    return persist_export_artifact(exports, storage, workspace_id, project_id, name, export_type, content, storage_ref=storage_ref)
