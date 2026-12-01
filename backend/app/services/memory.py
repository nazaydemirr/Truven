from dataclasses import dataclass
from typing import Dict, Optional, Tuple
from uuid import uuid4
from sqlalchemy import text


@dataclass(frozen=True)
class MappingEntry:
    source: str
    target: str
    confidence: float
    rationale: str


class WorkspaceMemory:
    """Approved mappings are strictly scoped to their originating workspace."""

    def __init__(self):
        self._entries: Dict[Tuple[str, str], MappingEntry] = {}
        self.audit_events = []

    def save(self, workspace_id: str, source: str, target: str, confidence: float, rationale: str) -> MappingEntry:
        entry = MappingEntry(source=source, target=target, confidence=confidence, rationale=rationale)
        self._entries[(workspace_id, source.casefold())] = entry
        return entry

    def find(self, workspace_id: str, source: str) -> Optional[MappingEntry]:
        entry = self._entries.get((workspace_id, source.casefold()))
        if entry:
            self.audit_events.append({"workspace_id": workspace_id, "action": "workspace_memory.reused", "source": source})
        return entry


class PostgresWorkspaceMemory:
    """Persistent approved mapping store; all reads include the workspace boundary."""

    def __init__(self, engine):
        self.engine = engine

    def save(self, workspace_id: str, source: str, target: str, confidence: float, rationale: str) -> MappingEntry:
        with self.engine.begin() as connection:
            connection.execute(
                text(
                    "INSERT INTO workspace_memory_entries (workspace_id, source, target, confidence, rationale) "
                    "VALUES (:workspace_id, :source, :target, :confidence, :rationale) "
                    "ON CONFLICT (workspace_id, source) DO UPDATE SET "
                    "target = EXCLUDED.target, confidence = EXCLUDED.confidence, rationale = EXCLUDED.rationale"
                ),
                {"workspace_id": workspace_id, "source": source, "target": target, "confidence": confidence, "rationale": rationale},
            )
        return MappingEntry(source, target, confidence, rationale)

    def find(self, workspace_id: str, source: str) -> Optional[MappingEntry]:
        with self.engine.begin() as connection:
            row = connection.execute(
                text(
                    "SELECT source, target, confidence, rationale FROM workspace_memory_entries "
                    "WHERE workspace_id = :workspace_id AND source = :source"
                ),
                {"workspace_id": workspace_id, "source": source},
            ).mappings().one_or_none()
            if row is not None:
                connection.execute(
                    text(
                        "INSERT INTO audit_events (id, workspace_id, action, resource_type, resource_id) "
                        "VALUES (:id, :workspace_id, :action, :resource_type, :resource_id)"
                    ),
                    {
                        "id": str(uuid4()),
                        "workspace_id": workspace_id,
                        "action": "workspace_memory.reused",
                        "resource_type": "workspace_memory_entry",
                        "resource_id": "{0}:{1}".format(workspace_id, source),
                    },
                )
        if row is None:
            return None
        return MappingEntry(row["source"], row["target"], float(row["confidence"]), row["rationale"])
