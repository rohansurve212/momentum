"""The `momentum_session` cookie. Flags are set here and nowhere else."""

from collections.abc import Awaitable, Callable
from datetime import timedelta

from fastapi import Request, Response

from app.config import settings

SESSION_COOKIE = "momentum_session"
SESSION_COOKIE_MAX_AGE = int(timedelta(days=30).total_seconds())


def _secure() -> bool:
    return settings.app_env != "development"


def set_session_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        SESSION_COOKIE,
        token,
        max_age=SESSION_COOKIE_MAX_AGE,
        path="/",
        secure=_secure(),
        httponly=True,
        samesite="lax",
    )


def clear_session_cookie(response: Response) -> None:
    response.delete_cookie(
        SESSION_COOKIE, path="/", secure=_secure(), httponly=True, samesite="lax"
    )


def refresh_cookie_later(request: Request, token: str) -> None:
    """Have the cookie re-set on whatever response this request ends with."""
    request.state.refreshed_token = token


async def send_refreshed_cookie(
    request: Request, call_next: Callable[[Request], Awaitable[Response]]
) -> Response:
    # A middleware, because an error handler builds a new response: anything set on the
    # one injected into a dependency would be lost.
    response = await call_next(request)
    if token := getattr(request.state, "refreshed_token", None):
        set_session_cookie(response, token)
    return response
