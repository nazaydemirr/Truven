from dataclasses import dataclass
from datetime import datetime, timezone
from uuid import uuid4
from typing import Optional
from sqlalchemy import text


@dataclass(frozen=True)
class ExportRecord:
    id: str
    workspace_id: str
    project_id: str
    name: str
    export_type: str
    state: str
    created_at: str
    storage_ref: Optional[str] = None


class ExportRepository:
    """Project-scoped export metadata; artifact storage is linked by later export workers."""

    def __init__(self):
        self._records: dict[str, ExportRecord] = {}

    def create(self, workspace_id: str, project_id: str, name: str, export_type: str, state: str, storage_ref: Optional[str] = None) -> ExportRecord:
        record = ExportRecord(f"exp_{uuid4().hex[:12]}", workspace_id, project_id, name, export_type, state, datetime.now(timezone.utc).isoformat(), storage_ref)
        self._records[record.id] = record
        return record

    def list_for_project(self, workspace_id: str, project_id: str) -> list[ExportRecord]:
        return [record for record in self._records.values() if record.workspace_id == workspace_id and record.project_id == project_id]

    def get_for_project(self, workspace_id: str, project_id: str, export_id: str) -> ExportRecord:
        record = self._records.get(export_id)
        if record is None or record.workspace_id != workspace_id or record.project_id != project_id:
            raise KeyError("Export not found")
        return record

    def find_for_storage_ref(self, workspace_id: str, project_id: str, storage_ref: str) -> Optional[ExportRecord]:
        return next(
            (
                record
                for record in self._records.values()
                if record.workspace_id == workspace_id and record.project_id == project_id and record.storage_ref == storage_ref
            ),
            None,
        )


class PostgresExportRepository:
    def __init__(self, engine): self.engine = engine

    def create(self, workspace_id: str, project_id: str, name: str, export_type: str, state: str, storage_ref: Optional[str] = None) -> ExportRecord:
        values = {"id": str(uuid4()), "workspace_id": workspace_id, "project_id": project_id, "name": name, "export_type": export_type, "state": state, "storage_ref": storage_ref}
        with self.engine.begin() as connection:
            row = connection.execute(
                text(
                    "INSERT INTO exports (id, workspace_id, project_id, name, export_type, state, storage_ref) "
                    "VALUES (:id, :workspace_id, :project_id, :name, :export_type, :state, :storage_ref) "
                    "RETURNING id, workspace_id, project_id, name, export_type, state, created_at, storage_ref"
                ),
                values,
            ).mappings().one()
        return ExportRecord(str(row["id"]), str(row["workspace_id"]), str(row["project_id"]), row["name"], row["export_type"], row["state"], row["created_at"].isoformat(), row["storage_ref"])

    def get_for_project(self, workspace_id: str, project_id: str, export_id: str) -> ExportRecord:
        with self.engine.connect() as connection:
            row = connection.execute(
                text("SELECT id, workspace_id, project_id, name, export_type, state, created_at, storage_ref FROM exports WHERE id = :id AND workspace_id = :workspace_id AND project_id = :project_id"),
                {"id": export_id, "workspace_id": workspace_id, "project_id": project_id},
            ).mappings().one_or_none()
        if row is None:
            raise KeyError("Export not found")
        return ExportRecord(str(row["id"]), str(row["workspace_id"]), str(row["project_id"]), row["name"], row["export_type"], row["state"], row["created_at"].isoformat(), row["storage_ref"])

    def find_for_storage_ref(self, workspace_id: str, project_id: str, storage_ref: str) -> Optional[ExportRecord]:
        with self.engine.connect() as connection:
            row = connection.execute(
                text(
                    "SELECT id, workspace_id, project_id, name, export_type, state, created_at, storage_ref "
                    "FROM exports WHERE workspace_id = :workspace_id AND project_id = :project_id AND storage_ref = :storage_ref "
                    "ORDER BY created_at DESC LIMIT 1"
                ),
                {"workspace_id": workspace_id, "project_id": project_id, "storage_ref": storage_ref},
            ).mappings().one_or_none()
        if row is None:
            return None
        return ExportRecord(str(row["id"]), str(row["workspace_id"]), str(row["project_id"]), row["name"], row["export_type"], row["state"], row["created_at"].isoformat(), row["storage_ref"])

    def list_for_project(self, workspace_id: str, project_id: str) -> list[ExportRecord]:
        with self.engine.connect() as connection:
            rows = connection.execute(text("SELECT id, workspace_id, project_id, name, export_type, state, created_at, storage_ref FROM exports WHERE workspace_id = :workspace_id AND project_id = :project_id ORDER BY created_at DESC"), {"workspace_id": workspace_id, "project_id": project_id}).mappings().all()
        return [ExportRecord(str(row["id"]), str(row["workspace_id"]), str(row["project_id"]), row["name"], row["export_type"], row["state"], row["created_at"].isoformat(), row["storage_ref"]) for row in rows]
