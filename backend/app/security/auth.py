from dataclasses import dataclass
from typing import Dict


class AuthenticationError(Exception):
    """Raised when a request has no trusted identity."""


@dataclass(frozen=True)
class AuthenticatedUser:
    id: str


class BearerTokenAuthenticator:
    """Provider-neutral adapter seam; production maps verified provider subjects to users."""

    def __init__(self, token_subjects: Dict[str, str]):
        self._token_subjects = token_subjects

    def authenticate(self, authorization_header: str) -> AuthenticatedUser:
        scheme, _, token = authorization_header.partition(" ")
        if scheme.lower() != "bearer" or not token or token not in self._token_subjects:
            raise AuthenticationError("Invalid or missing bearer token")
        return AuthenticatedUser(id=self._token_subjects[token])
