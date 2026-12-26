"""Error shape and CSRF, on probe routes that need no database."""

import logging

import pytest
from fastapi.testclient import TestClient
from httpx import Response
from pydantic import BaseModel
from sqlalchemy import create_engine
from sqlalchemy.exc import (
    IntegrityError,
    InterfaceError,
    OperationalError,
    ProgrammingError,
    SQLAlchemyError,
)

from app.main import create_app
from app.tools.health import check_database

CSRF = {"X-Requested-With": "momentum"}
UNSAFE_METHODS = ["POST", "PUT", "PATCH", "DELETE"]


class ProbeBody(BaseModel):
    answers: list[bool]


def make_client() -> TestClient:
    app = create_app()

    def echo(body: ProbeBody) -> None:
        return None

    def crash() -> None:
        raise RuntimeError("secret@example.com")

    def unreachable_database() -> None:
        # Nothing listens on port 1, so this is a real connection failure.
        create_engine("postgresql+psycopg://x:x@127.0.0.1:1/x").connect()

    app.add_api_route("/api/probe", echo, methods=UNSAFE_METHODS)
    app.add_api_route("/api/probe/crash", crash)
    app.add_api_route("/api/probe/unreachable", unreachable_database)
    return TestClient(app)


@pytest.mark.parametrize("method", UNSAFE_METHODS)
@pytest.mark.parametrize("headers", [{}, {"X-Requested-With": "XMLHttpRequest"}])
def test_state_changing_request_without_header_is_rejected(
    method: str, headers: dict[str, str]
) -> None:
    response = make_client().request(method, "/api/probe", headers=headers, content=b"{")

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "csrf_header_missing"


@pytest.mark.parametrize("path", ["/api/auth/logout", "/api/no-such-route", "/api/health"])
def test_csrf_check_covers_every_api_path(path: str) -> None:
    response = make_client().post(path)

    assert response.status_code == 403


@pytest.mark.parametrize("method", UNSAFE_METHODS)
def test_state_changing_request_with_header_passes(method: str) -> None:
    response = make_client().request(method, "/api/probe", headers=CSRF, json={"answers": []})

    assert response.status_code == 200


@pytest.mark.parametrize(
    "content", [b'{"answers": [true, "private-value"]}', b'{"private-value": 1}', b"private-value"]
)
def test_validation_error_never_contains_submitted_values(content: bytes) -> None:
    headers = CSRF | {"Content-Type": "application/json"}
    response = make_client().post("/api/probe", headers=headers, content=content)

    assert response.status_code == 422
    error = response.json()["error"]
    assert error["code"] == "validation_error"
    assert error["fields"]
    assert all(set(field) == {"loc", "msg"} for field in error["fields"])
    assert "private-value" not in response.text


def test_unknown_url_is_not_found() -> None:
    response = make_client().get("/api/no-such-route")

    assert response.status_code == 404
    assert response.json() == {"error": {"code": "not_found", "message": "Not found"}}


def test_wrong_method_is_method_not_allowed() -> None:
    response = make_client().get("/api/auth/logout")

    assert response.status_code == 405
    assert response.json()["error"]["code"] == "method_not_allowed"
    assert response.headers["allow"] == "POST"


def get_raising(error: SQLAlchemyError, path: str = "/api/probe/database") -> Response:
    """GET a route that raises `error`. On the health path, it replaces the database check."""
    app = create_app()

    def fail() -> None:
        raise error

    if path == "/api/health":
        app.dependency_overrides[check_database] = fail
    else:
        app.add_api_route(path, fail)
    return TestClient(app).get(path)


def test_unreachable_database_is_503() -> None:
    response = make_client().get("/api/probe/unreachable")

    assert response.status_code == 503
    assert response.json()["error"]["code"] == "database_unavailable"


@pytest.mark.parametrize(
    "error",
    [
        OperationalError("SELECT 1", {}, Exception("connection refused")),
        InterfaceError("SELECT 1", {}, Exception("closed"), connection_invalidated=True),
    ],
)
def test_connection_errors_are_503(error: SQLAlchemyError) -> None:
    response = get_raising(error)

    assert response.status_code == 503
    assert response.json()["error"]["code"] == "database_unavailable"


@pytest.mark.parametrize(
    "error",
    [
        IntegrityError("INSERT private-sql", {"email": "private-param"}, Exception("private-msg")),
        ProgrammingError("SELECT private-sql", {"p": "private-param"}, Exception("private-msg")),
        InterfaceError("SELECT private-sql", {}, Exception("private-msg")),
        SQLAlchemyError("private-msg"),
    ],
)
def test_other_database_errors_are_500_and_logged_safely(
    error: SQLAlchemyError, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.DEBUG)

    response = get_raising(error)

    assert response.status_code == 500
    assert response.json()["error"]["code"] == "internal_error"
    assert f"Unhandled {type(error).__name__} for user_id=None" in caplog.text
    assert "test_errors.py:" in caplog.text
    assert " in fail" in caplog.text
    assert "private-" not in response.text + caplog.text


@pytest.mark.parametrize(
    ("error", "logged"),
    [
        (OperationalError("SELECT 1", {}, Exception("refused")), False),
        (ProgrammingError("SELECT 1", {}, Exception("private-msg")), True),
    ],
)
def test_health_keeps_its_shape_for_any_database_error(
    error: SQLAlchemyError, logged: bool, caplog: pytest.LogCaptureFixture
) -> None:
    response = get_raising(error, "/api/health")

    assert response.status_code == 503
    assert response.json() == {"status": "error", "db": "error"}
    assert ("Unhandled ProgrammingError" in caplog.text) is logged
    assert "private-msg" not in caplog.text


def test_unhandled_exception_hides_its_message(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.DEBUG)

    # The client raises if the exception escapes the app, so this also proves it doesn't.
    response = make_client().get("/api/probe/crash")

    assert response.status_code == 500
    assert response.json() == {
        "error": {"code": "internal_error", "message": "Something went wrong"}
    }
    assert "Unhandled RuntimeError for user_id=None" in caplog.text
    assert "secret@example.com" not in caplog.text
