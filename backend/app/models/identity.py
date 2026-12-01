from dataclasses import dataclass
from datetime import datetime, timezone
from uuid import uuid4
from sqlalchemy import text


@dataclass(frozen=True)
class Workspace:
    id: str
    name: str


@dataclass(frozen=True)
class User:
    id: str
    external_subject: str


@dataclass(frozen=True)
class AuditEvent:
    actor_id: str
    workspace_id: str
    action: str
    occurred_at: str


class WorkspaceRepository:
    """Workspace scope contract; replaced by PostgreSQL adapter during persistence wiring."""
    def __init__(self):
        self._workspaces = {}
        self._users = {}
        self._memberships = {}
        self._resources = {}
        self._audit_events = []

    def create_workspace(self, name: str) -> Workspace:
        workspace = Workspace(f"ws_{uuid4().hex[:12]}", name)
        self._workspaces[workspace.id] = workspace
        return workspace

    def ensure_workspace(self, workspace_id: str, name: str) -> Workspace:
        if workspace_id not in self._workspaces:
            self._workspaces[workspace_id] = Workspace(workspace_id, name)
        return self._workspaces[workspace_id]

    def create_user(self, external_subject: str) -> User:
        user = User(f"usr_{uuid4().hex[:12]}", external_subject)
        self._users[user.id] = user
        return user

    def add_member(self, workspace_id: str, user_id: str, role: str) -> None:
        if workspace_id not in self._workspaces or user_id not in self._users:
            raise KeyError("Workspace or user not found")
        if role not in {"owner", "member"}:
            raise ValueError("Unsupported workspace role")
        self._memberships[(workspace_id, user_id)] = role

    def member_role(self, workspace_id: str, user_id: str):
        return self._memberships.get((workspace_id, user_id))

    def add_resource(self, workspace_id: str, resource_id: str) -> None:
        if workspace_id not in self._workspaces:
            raise KeyError("Workspace not found")
        self._resources[(workspace_id, resource_id)] = resource_id

    def get_resource(self, workspace_id: str, resource_id: str):
        return self._resources.get((workspace_id, resource_id))

    def record_audit(self, actor_id: str, workspace_id: str, action: str) -> AuditEvent:
        event = AuditEvent(actor_id, workspace_id, action, datetime.now(timezone.utc).isoformat())
        self._audit_events.append(event)
        return event


class PostgresWorkspaceRepository:
    """Persistent workspace repository; every resource lookup includes workspace scope."""
    def __init__(self, engine):
        self.engine = engine

    def create_workspace(self, name: str) -> Workspace:
        workspace = Workspace(str(uuid4()), name)
        with self.engine.begin() as connection:
            connection.execute(text("INSERT INTO workspaces (id, name) VALUES (:id, :name)"), {"id": workspace.id, "name": name})
        return workspace

    def ensure_workspace(self, workspace_id: str, name: str) -> Workspace:
        with self.engine.begin() as connection:
            row = connection.execute(
                text(
                    "INSERT INTO workspaces (id, name) VALUES (:id, :name) "
                    "ON CONFLICT (id) DO UPDATE SET name = workspaces.name "
                    "RETURNING id, name"
                ),
                {"id": workspace_id, "name": name},
            ).mappings().one()
        return Workspace(str(row["id"]), row["name"])

    def create_user(self, external_subject: str) -> User:
        user = User(str(uuid4()), external_subject)
        with self.engine.begin() as connection:
            connection.execute(text("INSERT INTO users (id, external_subject) VALUES (:id, :external_subject)"), user.__dict__)
        return user

    def ensure_user(self, user_id: str, external_subject: str) -> User:
        """Persist a known development identity without creating duplicates."""
        with self.engine.begin() as connection:
            row = connection.execute(
                text(
                    "INSERT INTO users (id, external_subject) VALUES (:id, :external_subject) "
                    "ON CONFLICT (id) DO UPDATE SET external_subject = users.external_subject "
                    "RETURNING id, external_subject"
                ),
                {"id": user_id, "external_subject": external_subject},
            ).mappings().one()
        return User(str(row["id"]), row["external_subject"])

    def add_member(self, workspace_id: str, user_id: str, role: str) -> None:
        if role not in {"owner", "member"}:
            raise ValueError("Unsupported workspace role")
        with self.engine.begin() as connection:
            connection.execute(text("INSERT INTO workspace_members (workspace_id, user_id, role) VALUES (:workspace_id, :user_id, :role) ON CONFLICT (workspace_id, user_id) DO UPDATE SET role = EXCLUDED.role"), {"workspace_id": workspace_id, "user_id": user_id, "role": role})

    def member_role(self, workspace_id: str, user_id: str):
        with self.engine.connect() as connection:
            return connection.execute(text("SELECT role FROM workspace_members WHERE workspace_id = :workspace_id AND user_id = :user_id"), {"workspace_id": workspace_id, "user_id": user_id}).scalar_one_or_none()

    def record_audit(self, actor_id: str, workspace_id: str, action: str) -> AuditEvent:
        event = AuditEvent(actor_id, workspace_id, action, datetime.now(timezone.utc).isoformat())
        with self.engine.begin() as connection:
            connection.execute(text("INSERT INTO audit_events (id, actor_id, workspace_id, action, occurred_at) VALUES (:id, :actor_id, :workspace_id, :action, :occurred_at)"), {"id": str(uuid4()), **event.__dict__})
        return event
