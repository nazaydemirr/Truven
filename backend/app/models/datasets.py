from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Dict, Optional
from uuid import uuid4
from sqlalchemy import text


@dataclass(frozen=True)
class Dataset:
    id: str
    workspace_id: str
    name: str
    created_at: str
    project_id: Optional[str] = None


@dataclass(frozen=True)
class DatasetVersion:
    id: str
    dataset_id: str
    storage_ref: str
    row_count: int
    parent_version_id: Optional[str]
    operation_id: Optional[str]
    idempotency_key: Optional[str]
    created_at: str


class DatasetRepository:
    """Keeps raw versions immutable and represents each transformation as a child version."""

    def __init__(self):
        self._datasets: Dict[str, Dataset] = {}
        self._versions: Dict[str, DatasetVersion] = {}
        self._versions_by_idempotency_key: Dict[str, DatasetVersion] = {}

    def create_dataset(self, workspace_id: str, name: str, project_id: Optional[str] = None) -> Dataset:
        dataset = Dataset(
            id=f"ds_{uuid4().hex[:12]}",
            workspace_id=workspace_id,
            name=name,
            created_at=datetime.now(timezone.utc).isoformat(),
            project_id=project_id,
        )
        self._datasets[dataset.id] = dataset
        return dataset

    def list_for_project(self, workspace_id: str, project_id: str) -> list[Dataset]:
        return [dataset for dataset in self._datasets.values() if dataset.workspace_id == workspace_id and dataset.project_id == project_id]

    def get_version(self, version_id: str) -> DatasetVersion:
        return self._versions[version_id]

    def find_clean_version(self, dataset_id: str, idempotency_key: str) -> Optional[DatasetVersion]:
        version = self._versions_by_idempotency_key.get(idempotency_key)
        return version if version and version.dataset_id == dataset_id else None

    def create_raw_version(self, dataset_id: str, storage_ref: str, row_count: int, source_file_id: Optional[str] = None) -> DatasetVersion:
        return self._create_version(dataset_id, storage_ref, row_count, None, None)

    def create_clean_version(
        self,
        dataset_id: str,
        parent_version_id: str,
        storage_ref: str,
        row_count: int,
        operation_id: str,
        idempotency_key: Optional[str] = None,
    ) -> DatasetVersion:
        parent = self._versions.get(parent_version_id)
        if parent is None or parent.dataset_id != dataset_id:
            raise ValueError("Parent version must belong to the dataset")
        if idempotency_key and idempotency_key in self._versions_by_idempotency_key:
            return self._versions_by_idempotency_key[idempotency_key]
        version = self._create_version(dataset_id, storage_ref, row_count, parent_version_id, operation_id, idempotency_key)
        if idempotency_key:
            self._versions_by_idempotency_key[idempotency_key] = version
        return version

    def _create_version(
        self,
        dataset_id: str,
        storage_ref: str,
        row_count: int,
        parent_version_id: Optional[str],
        operation_id: Optional[str],
        idempotency_key: Optional[str] = None,
    ) -> DatasetVersion:
        if dataset_id not in self._datasets:
            raise KeyError("Dataset not found")
        if row_count < 0:
            raise ValueError("Row count cannot be negative")
        version = DatasetVersion(
            id=f"dsv_{uuid4().hex[:12]}",
            dataset_id=dataset_id,
            storage_ref=storage_ref,
            row_count=row_count,
            parent_version_id=parent_version_id,
            operation_id=operation_id,
            idempotency_key=idempotency_key,
            created_at=datetime.now(timezone.utc).isoformat(),
        )
        self._versions[version.id] = version
        return version


class PostgresDatasetRepository:
    """PostgreSQL adapter that records immutable version chains and idempotent retries."""

    def __init__(self, engine):
        self.engine = engine

    def create_dataset(self, workspace_id: str, name: str, project_id: Optional[str] = None) -> Dataset:
        dataset = Dataset(str(uuid4()), workspace_id, name, datetime.now(timezone.utc).isoformat(), project_id)
        with self.engine.begin() as connection:
            connection.execute(
                text("INSERT INTO datasets (id, workspace_id, name, project_id) VALUES (:id, :workspace_id, :name, :project_id)"),
                {"id": dataset.id, "workspace_id": dataset.workspace_id, "name": dataset.name, "project_id": dataset.project_id},
            )
        return dataset

    def list_for_project(self, workspace_id: str, project_id: str) -> list[Dataset]:
        with self.engine.connect() as connection:
            rows = connection.execute(
                text("SELECT id, workspace_id, name, project_id, created_at FROM datasets WHERE workspace_id = :workspace_id AND project_id = :project_id ORDER BY created_at DESC"),
                {"workspace_id": workspace_id, "project_id": project_id},
            ).mappings().all()
        return [Dataset(str(row["id"]), str(row["workspace_id"]), row["name"], row["created_at"].isoformat(), str(row["project_id"])) for row in rows]

    def get_version(self, version_id: str) -> DatasetVersion:
        with self.engine.connect() as connection:
            row = connection.execute(
                text(
                    "SELECT id, dataset_id, storage_ref, row_count, parent_version_id, operation_id, idempotency_key, created_at "
                    "FROM dataset_versions WHERE id = :id"
                ),
                {"id": version_id},
            ).mappings().one_or_none()
        if row is None:
            raise KeyError("Dataset version not found")
        return DatasetVersion(
            id=str(row["id"]),
            dataset_id=str(row["dataset_id"]),
            storage_ref=row["storage_ref"],
            row_count=row["row_count"],
            parent_version_id=str(row["parent_version_id"]) if row["parent_version_id"] else None,
            operation_id=row["operation_id"],
            idempotency_key=row["idempotency_key"],
            created_at=row["created_at"].isoformat(),
        )

    def get_version_for_project(self, workspace_id: str, project_id: str, version_id: str) -> DatasetVersion:
        with self.engine.connect() as connection:
            row = connection.execute(
                text(
                    "SELECT dv.id, dv.dataset_id, dv.storage_ref, dv.row_count, dv.parent_version_id, dv.operation_id, dv.idempotency_key, dv.created_at "
                    "FROM dataset_versions dv JOIN datasets d ON d.id = dv.dataset_id "
                    "WHERE dv.id = :version_id AND d.workspace_id = :workspace_id AND d.project_id = :project_id"
                ),
                {"version_id": version_id, "workspace_id": workspace_id, "project_id": project_id},
            ).mappings().one_or_none()
        if row is None:
            raise KeyError("Dataset version not found in selected project")
        return DatasetVersion(
            id=str(row["id"]),
            dataset_id=str(row["dataset_id"]),
            storage_ref=row["storage_ref"],
            row_count=row["row_count"],
            parent_version_id=str(row["parent_version_id"]) if row["parent_version_id"] else None,
            operation_id=row["operation_id"],
            idempotency_key=row["idempotency_key"],
            created_at=row["created_at"].isoformat(),
        )

    def get_raw_version_for_project(self, workspace_id: str, project_id: str, dataset_id: str) -> DatasetVersion:
        """Return the original uploaded version for a dataset in the selected project."""
        with self.engine.connect() as connection:
            row = connection.execute(
                text(
                    "SELECT dv.id, dv.dataset_id, dv.storage_ref, dv.row_count, dv.parent_version_id, dv.operation_id, dv.idempotency_key, dv.created_at "
                    "FROM dataset_versions dv JOIN datasets d ON d.id = dv.dataset_id "
                    "WHERE dv.dataset_id = :dataset_id AND d.workspace_id = :workspace_id AND d.project_id = :project_id "
                    "AND dv.parent_version_id IS NULL ORDER BY dv.created_at DESC LIMIT 1"
                ),
                {"dataset_id": dataset_id, "workspace_id": workspace_id, "project_id": project_id},
            ).mappings().one_or_none()
        if row is None:
            raise KeyError("Raw dataset version not found in selected project")
        return DatasetVersion(
            id=str(row["id"]),
            dataset_id=str(row["dataset_id"]),
            storage_ref=row["storage_ref"],
            row_count=row["row_count"],
            parent_version_id=str(row["parent_version_id"]) if row["parent_version_id"] else None,
            operation_id=row["operation_id"],
            idempotency_key=row["idempotency_key"],
            created_at=row["created_at"].isoformat(),
        )

    def list_clean_versions_for_project(self, workspace_id: str, project_id: str) -> list[DatasetVersion]:
        with self.engine.connect() as connection:
            rows = connection.execute(
                text(
                    "SELECT dv.id, dv.dataset_id, dv.storage_ref, dv.row_count, dv.parent_version_id, dv.operation_id, dv.idempotency_key, dv.created_at "
                    "FROM dataset_versions dv JOIN datasets d ON d.id = dv.dataset_id "
                    "WHERE d.workspace_id = :workspace_id AND d.project_id = :project_id "
                    "AND dv.parent_version_id IS NOT NULL AND dv.operation_id = 'cleaning.v1' ORDER BY dv.created_at DESC"
                ),
                {"workspace_id": workspace_id, "project_id": project_id},
            ).mappings().all()
        return [DatasetVersion(str(row["id"]), str(row["dataset_id"]), row["storage_ref"], row["row_count"], str(row["parent_version_id"]), row["operation_id"], row["idempotency_key"], row["created_at"].isoformat()) for row in rows]

    def find_clean_version(self, dataset_id: str, idempotency_key: str) -> Optional[DatasetVersion]:
        with self.engine.connect() as connection:
            row = connection.execute(
                text(
                    "SELECT id, dataset_id, storage_ref, row_count, parent_version_id, operation_id, idempotency_key, created_at "
                    "FROM dataset_versions WHERE dataset_id = :dataset_id AND idempotency_key = :idempotency_key"
                ),
                {"dataset_id": dataset_id, "idempotency_key": idempotency_key},
            ).mappings().one_or_none()
        if row is None:
            return None
        return DatasetVersion(
            id=str(row["id"]),
            dataset_id=str(row["dataset_id"]),
            storage_ref=row["storage_ref"],
            row_count=row["row_count"],
            parent_version_id=str(row["parent_version_id"]) if row["parent_version_id"] else None,
            operation_id=row["operation_id"],
            idempotency_key=row["idempotency_key"],
            created_at=row["created_at"].isoformat(),
        )

    def create_raw_version(self, dataset_id: str, storage_ref: str, row_count: int, source_file_id: Optional[str] = None) -> DatasetVersion:
        return self._insert_version(dataset_id, storage_ref, row_count, None, None, None, source_file_id)

    def create_clean_version(
        self,
        dataset_id: str,
        parent_version_id: str,
        storage_ref: str,
        row_count: int,
        operation_id: str,
        idempotency_key: Optional[str] = None,
    ) -> DatasetVersion:
        return self._insert_version(dataset_id, storage_ref, row_count, parent_version_id, operation_id, idempotency_key)

    def _insert_version(
        self,
        dataset_id: str,
        storage_ref: str,
        row_count: int,
        parent_version_id: Optional[str],
        operation_id: Optional[str],
        idempotency_key: Optional[str],
        source_file_id: Optional[str] = None,
    ) -> DatasetVersion:
        if row_count < 0:
            raise ValueError("Row count cannot be negative")
        values = {
            "id": str(uuid4()),
            "dataset_id": dataset_id,
            "storage_ref": storage_ref,
            "row_count": row_count,
            "parent_version_id": parent_version_id,
            "operation_id": operation_id,
            "idempotency_key": idempotency_key,
            "source_file_id": source_file_id,
        }
        with self.engine.begin() as connection:
            if idempotency_key:
                row = connection.execute(
                    text(
                        "INSERT INTO dataset_versions "
                        "(id, dataset_id, source_file_id, storage_ref, row_count, parent_version_id, operation_id, idempotency_key) "
                        "VALUES (:id, :dataset_id, :source_file_id, :storage_ref, :row_count, :parent_version_id, :operation_id, :idempotency_key) "
                        "ON CONFLICT (dataset_id, idempotency_key) DO UPDATE "
                        "SET idempotency_key = EXCLUDED.idempotency_key "
                        "RETURNING id, dataset_id, storage_ref, row_count, parent_version_id, operation_id, idempotency_key, created_at"
                    ),
                    values,
                ).mappings().one()
            else:
                row = connection.execute(
                    text(
                        "INSERT INTO dataset_versions "
                        "(id, dataset_id, source_file_id, storage_ref, row_count, parent_version_id, operation_id) "
                        "VALUES (:id, :dataset_id, :source_file_id, :storage_ref, :row_count, :parent_version_id, :operation_id) "
                        "RETURNING id, dataset_id, storage_ref, row_count, parent_version_id, operation_id, idempotency_key, created_at"
                    ),
                    values,
                ).mappings().one()
        return DatasetVersion(
            id=str(row["id"]),
            dataset_id=str(row["dataset_id"]),
            storage_ref=row["storage_ref"],
            row_count=row["row_count"],
            parent_version_id=str(row["parent_version_id"]) if row["parent_version_id"] else None,
            operation_id=row["operation_id"],
            idempotency_key=row["idempotency_key"],
            created_at=row["created_at"].isoformat(),
        )
