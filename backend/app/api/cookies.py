"""The `momentum_session` cookie. Flags are set here and nowhere else."""

from datetime import timedelta

from fastapi import Response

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
