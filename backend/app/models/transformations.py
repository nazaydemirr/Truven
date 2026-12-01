"""Durable, user-readable lineage for approved dataset transformations."""
import json
from dataclasses import dataclass
from typing import Optional
from uuid import uuid4

from sqlalchemy import text


@dataclass(frozen=True)
class TransformationRecord:
    dataset_version_id: str
    operation_id: str
    parameters: dict


class PostgresTransformationRepository:
    def __init__(self, engine):
        self.engine = engine

    def record(self, dataset_version_id: str, operation_id: str, parameters: dict) -> None:
        with self.engine.begin() as connection:
            connection.execute(
                text("INSERT INTO transformations (id, dataset_version_id, operation_id, parameters) VALUES (:id, :dataset_version_id, :operation_id, CAST(:parameters AS jsonb))"),
                {"id": str(uuid4()), "dataset_version_id": dataset_version_id, "operation_id": operation_id, "parameters": json.dumps(parameters)},
            )

    def latest_for_version(self, dataset_version_id: str) -> Optional[TransformationRecord]:
        with self.engine.connect() as connection:
            row = connection.execute(
                text("SELECT dataset_version_id, operation_id, parameters FROM transformations WHERE dataset_version_id = :dataset_version_id ORDER BY created_at DESC LIMIT 1"),
                {"dataset_version_id": dataset_version_id},
            ).mappings().one_or_none()
        if row is None:
            return None
        return TransformationRecord(str(row["dataset_version_id"]), row["operation_id"], row["parameters"] or {})
