from typing import Dict, Tuple


class AuthorizationError(Exception):
    """Raised when an authenticated user is outside the workspace boundary."""


class WorkspaceAccessPolicy:
    def __init__(self, memberships: Dict[Tuple[str, str], str]):
        self._memberships = memberships

    def require_member(self, workspace_id: str, user_id: str) -> str:
        role = self._memberships.get((workspace_id, user_id))
        if role is None:
            raise AuthorizationError("Workspace membership is required")
        return role
