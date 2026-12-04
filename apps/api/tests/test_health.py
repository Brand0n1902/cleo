import asyncio
import time
from collections.abc import Callable, Coroutine
from typing import Any

import pytest
from fastapi.testclient import TestClient

from cleo.api.app import create_app
from cleo.api.routers import health


def client_with_database_check(check: Callable[[], Coroutine[Any, Any, None]]) -> TestClient:
    app = create_app()
    app.dependency_overrides[health.get_database_check] = lambda: check
    return TestClient(app)


async def database_ok() -> None:
    return None


async def database_down() -> None:
    raise ConnectionError("could not connect to server db.internal:5432 as user secret_user")


async def database_hangs() -> None:
    await asyncio.sleep(60)


async def database_hangs_even_when_cancelled() -> None:
    # Like a paused server: closing the cancelled connection hangs as well.
    try:
        await asyncio.sleep(60)
    finally:
        await asyncio.sleep(60)


def test_returns_ok_when_database_answers() -> None:
    response = client_with_database_check(database_ok).get("/api/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "ok"}


def test_returns_degraded_without_internal_details_when_database_fails() -> None:
    response = client_with_database_check(database_down).get("/api/health")

    assert response.status_code == 503
    assert response.json() == {"status": "degraded", "database": "unavailable"}
    assert "db.internal" not in response.text
    assert "secret_user" not in response.text


def test_returns_degraded_within_timeout_when_database_hangs(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(health, "DATABASE_TIMEOUT_SECONDS", 0.1)

    response = client_with_database_check(database_hangs).get("/api/health")

    assert response.status_code == 503
    assert response.json() == {"status": "degraded", "database": "unavailable"}


def test_does_not_require_authentication() -> None:
    response = client_with_database_check(database_ok).get("/api/health")

    assert response.status_code not in (401, 403)


def test_responds_at_the_deadline_even_if_cleanup_hangs(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(health, "DATABASE_TIMEOUT_SECONDS", 0.1)

    started = time.monotonic()
    response = client_with_database_check(database_hangs_even_when_cancelled).get("/api/health")
    elapsed = time.monotonic() - started

    assert response.status_code == 503
    assert elapsed < 1
