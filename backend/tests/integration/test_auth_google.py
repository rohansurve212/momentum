"""Spec 002 Part 1: Google login and callback. Google is mocked; no request leaves the process."""

import logging
from collections.abc import Callable
from typing import Any
from unittest.mock import AsyncMock
from urllib.parse import parse_qs, urlsplit

import httpx
import pytest
from authlib.integrations.base_client import InvalidIDTokenError
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.oauth import google
from app.config import settings
from app.db import get_session
from app.main import app, create_app
from app.models import User, UserSession
from app.schemas.auth import GoogleIdentity
from app.tools.auth import complete_google_sign_in
from tests.integration.factories import add_user

FRONTEND = "http://localhost:5173"
LOGIN = "/api/auth/google/login"
CALLBACK = "/api/auth/google/callback"
CODE = "secret-authorization-code"
METADATA = {
    "issuer": "https://accounts.google.com",
    "authorization_endpoint": "https://accounts.google.com/o/oauth2/v2/auth",
    "token_endpoint": "https://oauth2.googleapis.com/token",
    "jwks_uri": "https://www.googleapis.com/oauth2/v3/certs",
    "_loaded_at": 1.0,
}

Handler = Callable[[httpx.Request], httpx.Response]


def no_network(request: httpx.Request) -> httpx.Response:
    raise AssertionError(f"Unmocked request to {request.url.host}")


def google_responds(monkeypatch: pytest.MonkeyPatch, handler: Handler) -> None:
    """Answer Authlib's HTTP calls. TestClient has its own transport and is unaffected."""

    async def handle(self: Any, request: httpx.Request) -> httpx.Response:
        return handler(request)

    monkeypatch.setattr(httpx.AsyncHTTPTransport, "handle_async_request", handle)


def raises(error: type[httpx.TransportError]) -> Handler:
    def handler(request: httpx.Request) -> httpx.Response:
        raise error("boom", request=request)

    return handler


def answers(status: int, body: dict[str, str]) -> Handler:
    return lambda request: httpx.Response(status, json=body, request=request)


@pytest.fixture(autouse=True)
def fake_google(monkeypatch: pytest.MonkeyPatch) -> None:
    google_responds(monkeypatch, no_network)
    monkeypatch.setattr(google, "server_metadata", dict(METADATA))
    monkeypatch.setattr(
        "app.tools.auth._ALLOWED_EMAILS", frozenset({"ana@example.com", "new@example.com"})
    )


def identity(monkeypatch: pytest.MonkeyPatch, **claims: Any) -> AsyncMock:
    """Mock the code exchange and ID-token parsing to yield these claims."""
    values = {"sub": "sub-ana", "email": "ana@example.com", "email_verified": True, "name": "Ana"}
    token = {"access_token": "access", "id_token": "id"}
    parse = AsyncMock(return_value=values | claims)
    monkeypatch.setattr(google, "fetch_access_token", AsyncMock(return_value=token))
    monkeypatch.setattr(google, "parse_id_token", parse)
    return parse


def start_login(client: TestClient) -> dict[str, str]:
    """Follow step 1 and return the parameters sent to Google."""
    response = client.get(LOGIN, follow_redirects=False)
    assert response.status_code == 302
    query = parse_qs(urlsplit(response.headers["location"]).query)
    return {name: values[0] for name, values in query.items()}


def callback(client: TestClient, **params: str) -> httpx.Response:
    return client.get(CALLBACK, params=params, follow_redirects=False)


def sign_in(client: TestClient) -> httpx.Response:
    return callback(client, code=CODE, state=start_login(client)["state"])


def count(db: Session, model: type[User] | type[UserSession]) -> int:
    return db.scalar(select(func.count()).select_from(model)) or 0


def assert_failed(response: httpx.Response, code: str) -> None:
    path = "/not-invited" if code == "not_invited" else f"/sign-in?error={code}"
    assert response.status_code == 302
    assert response.headers["location"] == FRONTEND + path
    assert "momentum_session=" not in response.headers.get("set-cookie", "")


def assert_nothing_created(db: Session) -> None:
    assert (count(db, User), count(db, UserSession)) == (0, 0)


def test_valid_identity_creates_a_user_and_session(
    db: Session, client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    parse = identity(monkeypatch)
    monkeypatch.setattr(settings, "app_env", "production")
    sent = start_login(client)

    response = callback(client, code=CODE, state=sent["state"])

    assert response.status_code == 302
    assert response.headers["location"] == f"{FRONTEND}/"
    assert parse.await_args is not None
    assert parse.await_args.kwargs["nonce"] == sent["nonce"]
    user = db.scalars(select(User)).one()
    assert (user.google_sub, user.email, user.display_name) == ("sub-ana", "ana@example.com", "Ana")
    assert user.onboarding_step == "consent"
    assert count(db, UserSession) == 1
    cookie = next(
        c for c in response.headers.get_list("set-cookie") if c.startswith("momentum_session=")
    )
    attributes = {part.strip().lower() for part in cookie.split(";")[1:]}
    assert {"httponly", "samesite=lax", "path=/", "max-age=2592000", "secure"} <= attributes
    assert client.get("/api/me").json()["email"] == "ana@example.com"


def test_second_login_reuses_the_user_and_updates_the_email(
    db: Session, client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    identity(monkeypatch)
    sign_in(client)
    identity(monkeypatch, email="New@Example.com", name=None)

    sign_in(client)

    user = db.scalars(select(User)).one()
    assert (user.email, user.display_name) == ("new@example.com", "Ana")
    assert count(db, UserSession) == 2


def test_mixed_case_email_is_accepted_and_stored_lowercase(
    db: Session, client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    identity(monkeypatch, email="ANA@Example.COM", name=None)

    assert sign_in(client).headers["location"] == f"{FRONTEND}/"

    user = db.scalars(select(User)).one()
    assert (user.email, user.display_name) == ("ana@example.com", None)


@pytest.mark.parametrize(
    ("claims", "code"),
    [
        ({"email": "stranger@example.com"}, "not_invited"),
        ({"email_verified": False}, "email_not_verified"),
        ({"email_verified": "true"}, "email_not_verified"),
        ({"email_verified": None}, "email_not_verified"),
        ({"email_verified": False, "email": "stranger@example.com"}, "email_not_verified"),
        ({"sub": None}, "auth_failed"),
        ({"email": None}, "auth_failed"),
    ],
)
def test_rejected_identity_creates_nothing(
    db: Session,
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
    claims: dict[str, Any],
    code: str,
) -> None:
    identity(monkeypatch, **claims)

    assert_failed(sign_in(client), code)

    assert_nothing_created(db)


@pytest.mark.parametrize("state", [{}, {"state": "forged"}])
def test_missing_or_wrong_state(
    db: Session, client: TestClient, monkeypatch: pytest.MonkeyPatch, state: dict[str, str]
) -> None:
    identity(monkeypatch)
    start_login(client)

    assert_failed(callback(client, code=CODE, **state), "auth_failed")

    assert_nothing_created(db)


def test_state_from_another_browser(
    db: Session, client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    identity(monkeypatch)
    state = start_login(client)["state"]
    client.cookies.clear()

    assert_failed(callback(client, code=CODE, state=state), "auth_failed")

    assert_nothing_created(db)


@pytest.mark.parametrize(
    ("error", "code"), [("access_denied", "cancelled"), ("server_error", "auth_failed")]
)
def test_error_returned_by_google(db: Session, client: TestClient, error: str, code: str) -> None:
    state = start_login(client)["state"]

    assert_failed(callback(client, error=error, state=state), code)

    assert_nothing_created(db)


def test_invalid_id_token(db: Session, client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    identity(monkeypatch).side_effect = InvalidIDTokenError()

    assert_failed(sign_in(client), "auth_failed")

    assert_nothing_created(db)


def test_token_response_without_an_id_token(
    db: Session, client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    google_responds(monkeypatch, answers(200, {"access_token": "a", "token_type": "Bearer"}))

    assert_failed(sign_in(client), "auth_failed")

    assert_nothing_created(db)


@pytest.mark.parametrize(
    ("handler", "code"),
    [
        (raises(httpx.ConnectError), "unavailable"),
        (raises(httpx.ReadTimeout), "unavailable"),
        (answers(400, {"error": "invalid_grant"}), "auth_failed"),
        (answers(500, {}), "auth_failed"),
    ],
)
def test_failed_code_exchange(
    db: Session,
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
    handler: Handler,
    code: str,
) -> None:
    google_responds(monkeypatch, handler)

    assert_failed(sign_in(client), code)

    assert_nothing_created(db)


@pytest.mark.parametrize(
    ("handler", "code"),
    [
        (raises(httpx.ConnectError), "unavailable"),
        (raises(httpx.ConnectTimeout), "unavailable"),
        (answers(500, {}), "auth_failed"),
    ],
)
def test_google_failing_at_login(
    client: TestClient, monkeypatch: pytest.MonkeyPatch, handler: Handler, code: str
) -> None:
    monkeypatch.setattr(google, "server_metadata", {})
    google_responds(monkeypatch, handler)

    assert_failed(client.get(LOGIN, follow_redirects=False), code)


def test_database_unreachable_during_the_callback(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    identity(monkeypatch)
    engine = create_engine("postgresql+psycopg://x:x@127.0.0.1:1/x")
    app.dependency_overrides[get_session] = lambda: Session(engine)

    assert_failed(sign_in(client), "unavailable")


@pytest.mark.parametrize("existing_sub", [None, "sub-ana"])
def test_email_of_another_user_is_a_conflict(
    db: Session, client: TestClient, monkeypatch: pytest.MonkeyPatch, existing_sub: str | None
) -> None:
    add_user(db, google_sub="sub-other", email="new@example.com")
    if existing_sub:
        add_user(db, google_sub=existing_sub, email="ana@example.com", display_name="Old")
    before = db.execute(select(User.google_sub, User.email, User.display_name)).all()
    identity(monkeypatch, email="new@example.com")

    assert_failed(sign_in(client), "account_conflict")

    assert db.execute(select(User.google_sub, User.email, User.display_name)).all() == before
    assert count(db, UserSession) == 0


def test_conflict_found_after_the_update_was_flushed_changes_nothing(
    db: Session, client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    add_user(db, google_sub="sub-other", email="new@example.com", display_name="Other")
    add_user(db, google_sub="sub-ana", email="ana@example.com", display_name="Old")
    db.commit()
    columns = select(User.google_sub, User.email, User.display_name, User.updated_at).order_by(
        User.google_sub
    )
    before = db.execute(columns).all()
    identity(monkeypatch, email="new@example.com", name="Changed")
    real_scalar = db.scalar
    lookups: list[Any] = []

    def owner_not_yet_visible(*args: Any, **kwargs: Any) -> Any:
        lookups.append(args)
        return None if len(lookups) == 2 else real_scalar(*args, **kwargs)

    updates: list[str] = []

    def record(conn: Any, cursor: Any, statement: str, *args: Any) -> None:
        if statement.startswith("UPDATE users"):
            updates.append(statement)

    monkeypatch.setattr(db, "scalar", owner_not_yet_visible)
    event.listen(db.connection().engine, "before_cursor_execute", record)
    try:
        response = sign_in(client)
    finally:
        event.remove(db.connection().engine, "before_cursor_execute", record)

    assert_failed(response, "account_conflict")
    assert len(updates) == 1  # The update reached the database and was rolled back.
    assert db.execute(columns).all() == before
    assert count(db, UserSession) == 0


def ana() -> GoogleIdentity:
    return GoogleIdentity(sub="sub-ana", email="ana@example.com", email_verified=True)


def test_user_and_session_are_committed_together_once(db: Session) -> None:
    commits: list[str] = []

    def record(session: Session) -> None:
        # Releasing a savepoint also fires this event, and saves nothing by itself.
        commits.append("savepoint" if session.in_nested_transaction() else "commit")

    event.listen(db, "before_commit", record)

    assert complete_google_sign_in(db, ana()).token

    assert commits == ["savepoint", "commit"]


def test_a_failed_session_insert_saves_no_user(
    db: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Not 64 hex characters, so the `sessions` CHECK constraint rejects the row.
    monkeypatch.setattr("app.tools.auth._hash_token", lambda token: "bad")

    with pytest.raises(IntegrityError):
        complete_google_sign_in(db, ana())
    db.rollback()

    assert_nothing_created(db)


def test_concurrent_first_sign_in_reuses_the_saved_user(
    db: Session, client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    add_user(db, google_sub="sub-ana", email="ana@example.com")
    db.commit()
    identity(monkeypatch)
    real_scalar = db.scalar
    misses = [None, None]

    def scalar_before_the_other_commit(*args: Any, **kwargs: Any) -> Any:
        return misses.pop() if misses else real_scalar(*args, **kwargs)

    monkeypatch.setattr(db, "scalar", scalar_before_the_other_commit)

    assert sign_in(client).headers["location"] == f"{FRONTEND}/"

    assert (count(db, User), count(db, UserSession)) == (1, 1)


def test_redirect_to_google_uses_the_configured_values(client: TestClient) -> None:
    response = client.get(LOGIN, headers={"Host": "localhost:8000"}, follow_redirects=False)

    location = urlsplit(response.headers["location"])
    sent = {name: values[0] for name, values in parse_qs(location.query).items()}
    assert location.netloc == "accounts.google.com"
    assert sent["redirect_uri"] == settings.google_redirect_uri
    assert sent["scope"] == "openid email profile"
    assert sent["prompt"] == "select_account"
    assert sent["code_challenge_method"] == "S256"
    assert sent["state"] and sent["nonce"] and sent["code_challenge"]


@pytest.mark.parametrize(("app_env", "secure"), [("development", False), ("production", True)])
def test_oauth_cookie_flags(monkeypatch: pytest.MonkeyPatch, app_env: str, secure: bool) -> None:
    monkeypatch.setattr(settings, "app_env", app_env)
    client = TestClient(create_app(), base_url="https://testserver")

    cookie = client.get(LOGIN, follow_redirects=False).headers["set-cookie"]

    assert cookie.startswith("momentum_oauth=")
    attributes = {part.strip().lower() for part in cookie.split(";")[1:]}
    assert {"httponly", "samesite=lax", "path=/", "max-age=600"} <= attributes
    assert ("secure" in attributes) is secure


@pytest.mark.parametrize("email", ["ana@example.com", "stranger@example.com"])
def test_oauth_cookie_is_cleared_after_the_callback(
    client: TestClient, monkeypatch: pytest.MonkeyPatch, email: str
) -> None:
    identity(monkeypatch, email=email)

    sign_in(client)

    assert "momentum_oauth" not in client.cookies


@pytest.mark.parametrize("email", ["ana@example.com", "stranger@example.com"])
def test_no_email_code_or_token_is_logged(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    email: str,
) -> None:
    identity(monkeypatch, email=email)
    caplog.set_level(logging.DEBUG)

    response = sign_in(client)

    # TestClient's own `httpx` logger records the request URL, which a server never does.
    logged = "\n".join(r.getMessage() for r in caplog.records if r.name != "httpx")
    assert email not in logged
    assert CODE not in logged
    if token := response.cookies.get("momentum_session"):
        assert token not in logged
    else:
        assert "Google sign-in failed: not_invited" in logged


@pytest.mark.parametrize(
    ("path", "logged"),
    [
        (f"{CALLBACK}?code={CODE}&state=abc", CALLBACK),
        (f"{CALLBACK}/?code={CODE}&state=abc", f"{CALLBACK}/"),
        ("/api/me?x=1", "/api/me?x=1"),
    ],
)
def test_access_log_drops_the_callback_query(
    caplog: pytest.LogCaptureFixture, path: str, logged: str
) -> None:
    caplog.set_level(logging.INFO, logger="uvicorn.access")

    logging.getLogger("uvicorn.access").info(
        '%s - "%s %s HTTP/%s" %d', "127.0.0.1:1", "GET", path, "1.1", 302
    )

    assert caplog.messages == [f'127.0.0.1:1 - "GET {logged} HTTP/1.1" 302']
