"""Spec 002 Part 1: sessions, `/api/me` and logout."""

import hashlib
import logging
from collections.abc import Generator
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import event, select, text
from sqlalchemy.orm import Session

from app.api.auth import CurrentUser
from app.config import settings
from app.db import get_session
from app.main import create_app
from app.models import UserSession
from app.tools.auth import create_session, get_user_for_session
from app.tools.db_session import DbSession
from tests.integration.factories import (
    COOKIE,
    CSRF,
    add_user,
    freeze,
    make_pause,
    make_session,
    sign_in,
)

START = datetime(2026, 3, 1, 12, tzinfo=UTC)


def sha256(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def stored_session(db: Session, token: str) -> UserSession | None:
    query = select(UserSession).where(UserSession.token_hash == sha256(token))
    return db.scalar(query.execution_options(populate_existing=True))


def cookie_attributes(set_cookie: str) -> set[str]:
    return {part.strip().lower() for part in set_cookie.split(";")[1:]}


def assert_cookie_cleared(set_cookie: str) -> None:
    assert set_cookie.startswith(f'{COOKIE}=""')
    assert {"max-age=0", "path=/"} <= cookie_attributes(set_cookie)


@pytest.fixture
def writes(db: Session) -> Generator[list[str], None, None]:
    """The INSERT, UPDATE and DELETE statements run while the test is listening."""
    statements: list[str] = []

    def record(conn: Any, cursor: Any, statement: str, *args: Any) -> None:
        if statement.lstrip().upper().startswith(("INSERT", "UPDATE", "DELETE")):
            statements.append(statement)

    connection = db.connection()
    event.listen(connection, "before_cursor_execute", record)
    yield statements
    event.remove(connection, "before_cursor_execute", record)


def test_me_returns_the_signed_in_user(db: Session, client: TestClient) -> None:
    user = add_user(db, display_name="Ana", onboarding_step="profile")
    client.cookies.set(COOKIE, create_session(db, user.id))

    response = client.get("/api/me")

    assert response.status_code == 200
    assert response.json() == {
        "id": str(user.id),
        "email": user.email,
        "display_name": "Ana",
        "onboarding_step": "profile",
        "is_paused": False,
    }
    assert "set-cookie" not in response.headers


@pytest.mark.parametrize(("cleared", "expected"), [(False, True), (True, False)])
def test_me_reports_an_active_pause(
    db: Session, client: TestClient, cleared: bool, expected: bool
) -> None:
    user = add_user(db)
    cleared_at = datetime.now(UTC) + timedelta(days=1) if cleared else None
    db.add(make_pause(user.id, cleared_at=cleared_at))
    client.cookies.set(COOKIE, create_session(db, user.id))

    assert client.get("/api/me").json()["is_paused"] is expected


@pytest.mark.parametrize("token", [None, "unknown-token"])
def test_me_without_a_valid_session(client: TestClient, token: str | None) -> None:
    if token:
        client.cookies.set(COOKIE, token)

    response = client.get("/api/me")

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "not_authenticated"
    assert_cookie_cleared(response.headers["set-cookie"])


def test_expired_session_is_rejected_and_deleted(db: Session, client: TestClient) -> None:
    past = datetime.now(UTC) - timedelta(days=31)
    row = make_session(
        add_user(db).id,
        token_hash=sha256("old-token"),
        created_at=past,
        last_seen_at=past,
        expires_at=past + timedelta(days=30),
    )
    db.add(row)
    db.flush()
    client.cookies.set(COOKIE, "old-token")

    response = client.get("/api/me")

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "not_authenticated"
    assert_cookie_cleared(response.headers["set-cookie"])
    assert stored_session(db, "old-token") is None


def test_new_session_expires_30_days_after_creation(
    db: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    freeze(monkeypatch, START)

    row = stored_session(db, create_session(db, add_user(db).id))

    assert row is not None
    assert row.created_at == row.last_seen_at == START
    assert row.expires_at == START + timedelta(days=30)


@pytest.mark.parametrize("age", [timedelta(hours=23), timedelta(days=1)])
def test_recent_session_writes_nothing(
    db: Session,
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
    writes: list[str],
    age: timedelta,
) -> None:
    freeze(monkeypatch, START)
    sign_in(db, client)
    writes.clear()
    freeze(monkeypatch, START + age)

    response = client.get("/api/me")

    assert response.status_code == 200
    assert "set-cookie" not in response.headers
    assert writes == []


def test_older_session_is_extended_and_cookie_reset(
    db: Session, client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    freeze(monkeypatch, START)
    token = sign_in(db, client)
    later = START + timedelta(days=1, seconds=1)
    freeze(monkeypatch, later)

    response = client.get("/api/me")

    row = stored_session(db, token)
    assert row is not None
    assert row.last_seen_at == later
    assert row.expires_at == later + timedelta(days=30)
    assert response.headers["set-cookie"].startswith(f"{COOKIE}={token};")
    assert "max-age=2592000" in cookie_attributes(response.headers["set-cookie"])


@pytest.mark.parametrize(
    ("app_env", "secure"), [("development", False), ("test", True), ("production", True)]
)
def test_session_cookie_flags(
    db: Session,
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
    app_env: str,
    secure: bool,
) -> None:
    monkeypatch.setattr(settings, "app_env", app_env)
    freeze(monkeypatch, START)
    sign_in(db, client)
    freeze(monkeypatch, START + timedelta(days=2))

    attributes = cookie_attributes(client.get("/api/me").headers["set-cookie"])

    assert {"httponly", "samesite=lax", "path=/", "max-age=2592000"} <= attributes
    assert ("secure" in attributes) is secure


def test_logout_deletes_the_session(db: Session, client: TestClient) -> None:
    token = sign_in(db, client)

    response = client.post("/api/auth/logout", headers=CSRF)

    assert response.status_code == 204
    assert_cookie_cleared(response.headers["set-cookie"])
    assert stored_session(db, token) is None
    client.cookies.set(COOKIE, token)
    assert client.get("/api/me").status_code == 401


def test_logout_without_a_session(client: TestClient) -> None:
    assert client.post("/api/auth/logout", headers=CSRF).status_code == 204


def test_logout_without_csrf_header_keeps_the_session(db: Session, client: TestClient) -> None:
    token = sign_in(db, client)

    response = client.post("/api/auth/logout")

    assert response.status_code == 403
    assert stored_session(db, token) is not None


def test_only_the_token_hash_is_stored_or_logged(
    db: Session, client: TestClient, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.DEBUG)
    token = sign_in(db, client)
    client.get("/api/me")

    row = stored_session(db, token)
    assert row is not None
    assert row.token_hash == sha256(token)
    for table in ("sessions", "users"):
        dump = db.scalars(text(f"SELECT t::text FROM {table} t")).all()
        assert dump
        assert all(token not in line for line in dump)
    client.post("/api/auth/logout", headers=CSRF)
    assert token not in caplog.text


def test_session_lookup_does_not_expose_the_token_hash(db: Session) -> None:
    lookup = get_user_for_session(db, create_session(db, add_user(db).id))

    assert lookup is not None
    assert "token_hash" not in str(lookup.model_dump())


def test_unhandled_exception_logs_only_the_user_id(
    db: Session, caplog: pytest.LogCaptureFixture
) -> None:
    user = add_user(db)
    token = create_session(db, user.id)
    app = create_app()

    def crash(current: CurrentUser) -> None:
        raise RuntimeError(f"{current.email} {token}")

    app.add_api_route("/api/probe/crash", crash)
    app.dependency_overrides[get_session] = lambda: db
    client = TestClient(app, base_url="https://testserver")
    client.cookies.set(COOKIE, token)
    caplog.set_level(logging.DEBUG)

    response = client.get("/api/probe/crash")

    assert response.status_code == 500
    assert response.json()["error"]["code"] == "internal_error"
    assert user.email not in response.text + caplog.text
    assert token not in response.text + caplog.text
    assert f"user_id={user.id}" in caplog.text


def test_database_bug_logs_only_the_user_id(db: Session, caplog: pytest.LogCaptureFixture) -> None:
    user = add_user(db)
    token = create_session(db, user.id)
    # Read now: the failed insert leaves the shared session needing a rollback.
    user_id, email = user.id, user.email
    app = create_app()

    def insert_duplicate_email(current: CurrentUser, session: DbSession) -> None:
        add_user(session, email=current.email)

    app.add_api_route("/api/probe/duplicate", insert_duplicate_email)
    app.dependency_overrides[get_session] = lambda: db
    probe = TestClient(app, base_url="https://testserver")
    probe.cookies.set(COOKIE, token)
    caplog.set_level(logging.DEBUG)

    response = probe.get("/api/probe/duplicate")

    assert response.status_code == 500
    assert response.json()["error"]["code"] == "internal_error"
    assert f"Unhandled IntegrityError for user_id={user_id}" in caplog.text
    assert " in insert_duplicate_email" in caplog.text
    # The database's message and the SQL parameters both contain the email.
    assert email not in response.text + caplog.text
    assert "INSERT INTO" not in caplog.text


@pytest.mark.parametrize(
    ("path", "body", "status"),
    [
        ("/api/onboarding/readiness", {"answers": [False] * 4}, 409),
        ("/api/onboarding/readiness", {"answers": []}, 422),
        ("/api/probe/crash", {}, 500),
    ],
)
def test_refreshed_cookie_is_sent_with_error_responses(
    db: Session,
    monkeypatch: pytest.MonkeyPatch,
    path: str,
    body: dict[str, Any],
    status: int,
) -> None:
    def crash(current: CurrentUser) -> None:
        raise RuntimeError

    app = create_app()
    app.add_api_route("/api/probe/crash", crash, methods=["POST"])
    app.dependency_overrides[get_session] = lambda: db
    client = TestClient(app, base_url="https://testserver")
    freeze(monkeypatch, START)
    token = sign_in(db, client)
    later = START + timedelta(days=2)
    freeze(monkeypatch, later)

    response = client.post(path, headers=CSRF, json=body)

    assert response.status_code == status
    assert response.headers["set-cookie"].startswith(f"{COOKIE}={token};")
    assert "max-age=2592000" in cookie_attributes(response.headers["set-cookie"])
    db.rollback()  # What closing the request's session does: the refresh must survive it.
    row = stored_session(db, token)
    assert row is not None
    assert row.last_seen_at == later


def test_create_session_leaves_the_commit_to_its_caller(db: Session) -> None:
    user = add_user(db)
    db.commit()

    token = create_session(db, user.id)
    db.rollback()

    assert stored_session(db, token) is None
