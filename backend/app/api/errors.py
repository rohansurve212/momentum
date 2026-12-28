"""The one error shape, its handlers and the CSRF check (spec 002)."""

import logging
import traceback
from collections.abc import Awaitable, Callable, Mapping
from typing import Any

from fastapi import FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import DBAPIError, OperationalError, SQLAlchemyError
from starlette.exceptions import HTTPException

from app.api.cookies import clear_session_cookie
from app.tools.onboarding import (
    ConsentVersionMismatch,
    InvalidPlan,
    NoActiveReadinessPause,
    PlanStale,
    WrongStep,
)

logger = logging.getLogger(__name__)

CSRF_HEADER = "X-Requested-With"
CSRF_VALUE = "momentum"
STATE_CHANGING_METHODS = {"POST", "PUT", "PATCH", "DELETE"}
HEALTH_PATH = "/api/health"

CallNext = Callable[[Request], Awaitable[Response]]


class NotAuthenticated(Exception):
    pass


def error_response(
    status: int,
    code: str,
    message: str,
    headers: Mapping[str, str] | None = None,
    **extra: Any,
) -> JSONResponse:
    body = {"error": {"code": code, "message": message, **extra}}
    return JSONResponse(status_code=status, content=body, headers=headers)


def _handle_not_authenticated(request: Request, exc: NotAuthenticated) -> JSONResponse:
    response = error_response(401, "not_authenticated", "Sign in required")
    clear_session_cookie(response)
    return response


def _handle_wrong_step(request: Request, exc: WrongStep) -> JSONResponse:
    return error_response(
        409, "wrong_step", "Not available at this step", current_step=exc.current_step
    )


def _handle_no_readiness_pause(request: Request, exc: NoActiveReadinessPause) -> JSONResponse:
    return error_response(409, "no_active_readiness_pause", "No active readiness pause")


def _handle_consent_version(request: Request, exc: ConsentVersionMismatch) -> JSONResponse:
    return error_response(422, "consent_version_mismatch", "The consent text has changed")


def _handle_plan_stale(request: Request, exc: PlanStale) -> JSONResponse:
    return error_response(409, "plan_stale", "The plan dates have changed")


def _handle_invalid_plan(request: Request, exc: InvalidPlan) -> JSONResponse:
    fields = [error.model_dump() for error in exc.errors]
    return error_response(422, "validation_error", "Invalid input", fields=fields)


def _handle_validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
    # Only `loc` and `msg`: `input` and `ctx` can echo what the user submitted.
    fields = [{"loc": list(error["loc"]), "msg": error["msg"]} for error in exc.errors()]
    return error_response(422, "validation_error", "Invalid input", fields=fields)


def _handle_http_exception(request: Request, exc: HTTPException) -> JSONResponse:
    if exc.status_code == 404:
        return error_response(404, "not_found", "Not found", exc.headers)
    if exc.status_code == 405:
        return error_response(405, "method_not_allowed", "Method not allowed", exc.headers)
    # The only other one FastAPI raises here is a 400 for an unreadable body.
    return error_response(
        exc.status_code, "validation_error", "Invalid input", exc.headers, fields=[]
    )


def is_connection_failure(exc: SQLAlchemyError) -> bool:
    if isinstance(exc, OperationalError):
        return True
    return isinstance(exc, DBAPIError) and exc.connection_invalidated


def _handle_database_error(request: Request, exc: SQLAlchemyError) -> JSONResponse:
    unreachable = is_connection_failure(exc)
    # Anything else is a bug, so it is logged like any other unhandled exception.
    if not unreachable:
        _log_unhandled(request, exc)
    if request.url.path == HEALTH_PATH:
        return JSONResponse(status_code=503, content={"status": "error", "db": "error"})
    if unreachable:
        return error_response(503, "database_unavailable", "The database can't be reached")
    return _internal_error()


async def _require_csrf_header(request: Request, call_next: CallNext) -> Response:
    path = request.url.path
    under_api = path == "/api" or path.startswith("/api/")
    if (
        under_api
        and request.method in STATE_CHANGING_METHODS
        and request.headers.get(CSRF_HEADER) != CSRF_VALUE
    ):
        return error_response(403, "csrf_header_missing", f"Send {CSRF_HEADER}: {CSRF_VALUE}")
    return await call_next(request)


def _stack_locations(exc: Exception) -> str:
    """Where it was raised: file, line and function, with no source lines or values."""
    frames = traceback.extract_tb(exc.__traceback__)
    return "\n".join(f"  {frame.filename}:{frame.lineno} in {frame.name}" for frame in frames)


def _log_unhandled(request: Request, exc: Exception) -> None:
    # No `str(exc)`: messages can hold emails, tokens, submitted values or SQL parameters.
    logger.error(
        "Unhandled %s for user_id=%s\n%s",
        type(exc).__name__,
        getattr(request.state, "user_id", None),
        _stack_locations(exc),
    )


def _internal_error() -> JSONResponse:
    return error_response(500, "internal_error", "Something went wrong")


async def _handle_unhandled_errors(request: Request, call_next: CallNext) -> Response:
    # A middleware, not `exception_handler(Exception)`: Starlette re-raises after that
    # handler, and the server would then log the exception message.
    try:
        return await call_next(request)
    except Exception as exc:
        _log_unhandled(request, exc)
        return _internal_error()


def register_error_handling(app: FastAPI) -> None:
    app.exception_handler(NotAuthenticated)(_handle_not_authenticated)
    app.exception_handler(RequestValidationError)(_handle_validation_error)
    app.exception_handler(WrongStep)(_handle_wrong_step)
    app.exception_handler(NoActiveReadinessPause)(_handle_no_readiness_pause)
    app.exception_handler(ConsentVersionMismatch)(_handle_consent_version)
    app.exception_handler(PlanStale)(_handle_plan_stale)
    app.exception_handler(InvalidPlan)(_handle_invalid_plan)
    app.exception_handler(HTTPException)(_handle_http_exception)
    app.exception_handler(SQLAlchemyError)(_handle_database_error)
    # The last middleware added runs first, so it also covers the CSRF check.
    app.middleware("http")(_require_csrf_header)
    app.middleware("http")(_handle_unhandled_errors)
