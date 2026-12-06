"""Platform accounts: password checks and the session token carried in the cookie."""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from uuid import UUID

import jwt
from pwdlib import PasswordHash

SESSION_HOURS = 12
_hasher = PasswordHash.recommended()
# Verified when the email does not exist, so the response time does not reveal which emails do.
_DUMMY_HASH = _hasher.hash("cleo-dummy-password")


@dataclass(frozen=True)
class CurrentUser:
    id: UUID
    full_name: str
    email: str
    tenant_id: UUID | None
    tenant_name: str | None
    tenant_slug: str | None
    roles: frozenset[str]

    @property
    def is_owner(self) -> bool:
        return "OWNER" in self.roles


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password: str, password_hash: str | None) -> bool:
    if password_hash is None:
        _hasher.verify(password, _DUMMY_HASH)
        return False
    return _hasher.verify(password, password_hash)


def issue_session_token(user_id: UUID, secret: str, now: datetime | None = None) -> str:
    issued = now or datetime.now(UTC)
    claims = {"sub": str(user_id), "iat": issued, "exp": issued + timedelta(hours=SESSION_HOURS)}
    return jwt.encode(claims, secret, algorithm="HS256")


def read_session_token(token: str, secret: str) -> UUID | None:
    """The user id of a valid, unexpired token; None if it is expired, altered or malformed."""
    try:
        claims = jwt.decode(token, secret, algorithms=["HS256"], options={"require": ["exp"]})
        return UUID(claims["sub"])
    except (jwt.PyJWTError, KeyError, ValueError):
        return None
