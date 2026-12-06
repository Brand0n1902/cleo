from datetime import UTC, datetime, timedelta
from uuid import uuid4

import jwt

from cleo.application.accounts import (
    hash_password,
    issue_session_token,
    read_session_token,
    verify_password,
)

SECRET = "test-session-secret-0123456789abcdef"


def test_password_hash_verifies_only_the_right_password() -> None:
    password_hash = hash_password("clave-correcta")

    assert password_hash != "clave-correcta"
    assert verify_password("clave-correcta", password_hash)
    assert not verify_password("otra", password_hash)


def test_missing_user_never_verifies() -> None:
    assert not verify_password("cualquiera", None)


def test_session_token_round_trip() -> None:
    user_id = uuid4()

    assert read_session_token(issue_session_token(user_id, SECRET), SECRET) == user_id


def test_expired_token_is_rejected() -> None:
    old = datetime.now(UTC) - timedelta(hours=13)

    assert read_session_token(issue_session_token(uuid4(), SECRET, now=old), SECRET) is None


def test_altered_or_foreign_token_is_rejected() -> None:
    token = issue_session_token(uuid4(), SECRET)
    forged = jwt.encode(
        {"sub": str(uuid4()), "exp": 9999999999},
        "another-session-secret-0123456789abcdef",
        algorithm="HS256",
    )

    assert read_session_token(token[:-2] + "xx", SECRET) is None
    assert read_session_token(forged, SECRET) is None
    assert read_session_token("not-a-token", SECRET) is None
