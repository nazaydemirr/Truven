"""Persistent import and source-file metadata records."""
from dataclasses import dataclass
from uuid import uuid4
import json

from sqlalchemy import text


@dataclass(frozen=True)
class SourceFile:
    id: str
    import_id: str
    storage_ref: str


class PostgresImportRepository:
    def __init__(self, engine):
        self.engine = engine

    def record(self, import_record, parse_metadata: dict) -> SourceFile:
        source_file = SourceFile(str(uuid4()), import_record.id, import_record.storage_ref)
        with self.engine.begin() as connection:
            connection.execute(
                text(
                    "INSERT INTO imports (id, workspace_id, idempotency_key, state) "
                    "VALUES (:id, :workspace_id, :idempotency_key, 'PARSED') "
                    "ON CONFLICT (workspace_id, idempotency_key) DO NOTHING"
                ),
                {"id": import_record.id, "workspace_id": import_record.workspace_id, "idempotency_key": import_record.id},
            )
            row = connection.execute(
                text(
                    "INSERT INTO source_files (id, import_id, storage_ref, sha256, byte_size, parse_metadata) "
                    "VALUES (:id, :import_id, :storage_ref, :sha256, :byte_size, CAST(:parse_metadata AS jsonb)) "
                    "RETURNING id, import_id, storage_ref"
                ),
                {
                    "id": source_file.id,
                    "import_id": import_record.id,
                    "storage_ref": import_record.storage_ref,
                    "sha256": import_record.sha256,
                    "byte_size": import_record.byte_size,
                    "parse_metadata": json.dumps(parse_metadata),
                },
            ).mappings().one()
        return SourceFile(str(row["id"]), str(row["import_id"]), row["storage_ref"])

    def source_for_version(self, dataset_version_id: str) -> dict:
        with self.engine.connect() as connection:
            row = connection.execute(
                text(
                    "SELECT dv.storage_ref, i.workspace_id FROM dataset_versions dv "
                    "JOIN source_files sf ON sf.id = dv.source_file_id "
                    "JOIN imports i ON i.id = sf.import_id WHERE dv.id = :id"
                ),
                {"id": dataset_version_id},
            ).mappings().one()
        return {"storage_ref": row["storage_ref"], "workspace_id": str(row["workspace_id"])}

    def update_parse_metadata(self, dataset_version_id: str, parse_metadata: dict) -> None:
        with self.engine.begin() as connection:
            connection.execute(
                text(
                    "UPDATE source_files sf SET parse_metadata = CAST(:parse_metadata AS jsonb) "
                    "FROM dataset_versions dv WHERE dv.source_file_id = sf.id AND dv.id = :id"
                ),
                {"id": dataset_version_id, "parse_metadata": json.dumps(parse_metadata)},
            )

    def parse_metadata_for_version(self, dataset_version_id: str) -> dict:
        with self.engine.connect() as connection:
            row = connection.execute(
                text(
                    "SELECT sf.parse_metadata FROM source_files sf "
                    "JOIN dataset_versions dv ON dv.source_file_id = sf.id WHERE dv.id = :id"
                ),
                {"id": dataset_version_id},
            ).mappings().one_or_none()
        if row is None:
            raise KeyError(dataset_version_id)
        return row["parse_metadata"] or {}

    def persist_profile_and_quality(self, dataset_version_id: str, profile: dict, issues: list[dict]) -> None:
        with self.engine.begin() as connection:
            connection.execute(
                text(
                    "INSERT INTO data_profiles (id, dataset_version_id, profile) VALUES (:id, :dataset_version_id, CAST(:profile AS jsonb)) "
                    "ON CONFLICT (dataset_version_id) DO UPDATE SET profile = EXCLUDED.profile, updated_at = now()"
                ),
                {"id": str(uuid4()), "dataset_version_id": dataset_version_id, "profile": json.dumps(profile)},
            )
            connection.execute(text("DELETE FROM quality_issues WHERE dataset_version_id = :id"), {"id": dataset_version_id})
            for issue in issues:
                connection.execute(
                    text(
                        "INSERT INTO quality_issues (id, dataset_version_id, row_number, column_name, issue_type, recommended_action, reason_code) "
                        "VALUES (:id, :dataset_version_id, :row_number, :column_name, :issue_type, :recommended_action, :reason_code)"
                    ),
                    {
                        "id": str(uuid4()), "dataset_version_id": dataset_version_id,
                        "row_number": issue.get("row"), "column_name": issue.get("column"),
                        "issue_type": issue["type"], "recommended_action": issue["action"], "reason_code": issue["reason_code"],
                    },
                )

    def profile_and_issues_for_version(self, dataset_version_id: str) -> dict:
        with self.engine.connect() as connection:
            profile_row = connection.execute(
                text("SELECT profile FROM data_profiles WHERE dataset_version_id = :id"),
                {"id": dataset_version_id},
            ).mappings().one_or_none()
            if profile_row is None:
                raise KeyError(dataset_version_id)
            issue_rows = connection.execute(
                text(
                    "SELECT row_number, column_name, issue_type, recommended_action, reason_code "
                    "FROM quality_issues WHERE dataset_version_id = :id ORDER BY created_at, id"
                ),
                {"id": dataset_version_id},
            ).mappings().all()
        return {
            "profile": profile_row["profile"],
            "quality_issues": [
                {
                    "row": issue["row_number"],
                    "column": issue["column_name"],
                    "type": issue["issue_type"],
                    "action": issue["recommended_action"],
                    "reason_code": issue["reason_code"],
                }
                for issue in issue_rows
            ],
        }
