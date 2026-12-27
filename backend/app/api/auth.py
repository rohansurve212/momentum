import logging
from typing import Annotated

import httpx
from authlib.integrations.starlette_client import OAuthError
from fastapi import APIRouter, Depends, Request, Response
from fastapi.responses import RedirectResponse
from joserfc.errors import JoseError
from sqlalchemy.exc import SQLAlchemyError
from starlette.concurrency import run_in_threadpool

from app.api.cookies import (
    SESSION_COOKIE,
    clear_session_cookie,
    refresh_cookie_later,
    set_session_cookie,
)
from app.api.errors import NotAuthenticated, is_connection_failure
from app.api.oauth import google
from app.config import settings
from app.schemas.auth import GoogleIdentity, MeResponse, SessionUser
from app.tools.auth import (
    complete_google_sign_in,
    delete_session,
    get_user_for_session,
    is_user_paused,
)
from app.tools.db_session import DbSession

logger = logging.getLogger(__name__)

router = APIRouter()


def _frontend_redirect(path: str) -> RedirectResponse:
    return RedirectResponse(settings.frontend_url.rstrip("/") + path, status_code=302)


def _sign_in_failed(code: str) -> RedirectResponse:
    # The code only: no email, and no exception text.
    logger.warning("Google sign-in failed: %s", code)
    path = "/not-invited" if code == "not_invited" else f"/sign-in?error={code}"
    return _frontend_redirect(path)


@router.get("/auth/google/login")
async def google_login(request: Request) -> Response:
    try:
        # From settings, never from the request: behind the proxy its URL has the wrong port.
        # Always show the account chooser, so someone not invited can pick another account.
        return await google.authorize_redirect(
            request, settings.google_redirect_uri, prompt="select_account"
        )
    except httpx.TransportError:
        return _sign_in_failed("unavailable")
    except (OAuthError, httpx.HTTPError, ValueError, RuntimeError):
        return _sign_in_failed("auth_failed")


async def _finish_google_sign_in(request: Request, db: DbSession) -> Response:
    try:
        token = await google.authorize_access_token(request)
        claims = token["userinfo"]
        identity = GoogleIdentity(
            sub=claims.get("sub"),
            email=claims.get("email"),
            email_verified=claims.get("email_verified") is True,
            display_name=claims.get("name"),
        )
    except OAuthError as exc:
        return _sign_in_failed("cancelled" if exc.error == "access_denied" else "auth_failed")
    except httpx.TransportError:
        return _sign_in_failed("unavailable")
    except (httpx.HTTPError, JoseError, KeyError, ValueError):
        return _sign_in_failed("auth_failed")

    try:
        result = await run_in_threadpool(complete_google_sign_in, db, identity)
    except SQLAlchemyError as exc:
        if not is_connection_failure(exc):
            raise
        return _sign_in_failed("unavailable")

    if result.failure is not None or result.token is None:
        return _sign_in_failed(result.failure or "auth_failed")
    response = _frontend_redirect("/")
    set_session_cookie(response, result.token)
    return response


@router.get("/auth/google/callback")
async def google_callback(request: Request, db: DbSession) -> Response:
    response = await _finish_google_sign_in(request, db)
    # The state, nonce and PKCE verifier are only needed during the redirect.
    request.session.clear()
    return response


def current_user(request: Request, db: DbSession) -> SessionUser:
    token = request.cookies.get(SESSION_COOKIE)
    found = get_user_for_session(db, token) if token else None
    if token is None or found is None:
        raise NotAuthenticated
    # Read by the error log, which records the user id and nothing else.
    request.state.user_id = found.user.id
    if found.refreshed:
        refresh_cookie_later(request, token)
    return found.user


CurrentUser = Annotated[SessionUser, Depends(current_user)]


@router.get("/me")
def me(user: CurrentUser, db: DbSession) -> MeResponse:
    return MeResponse(**user.model_dump(), is_paused=is_user_paused(db, user.id))


@router.post("/auth/logout", status_code=204)
def logout(request: Request, db: DbSession) -> Response:
    token = request.cookies.get(SESSION_COOKIE)
    if token:
        delete_session(db, token)
    response = Response(status_code=204)
    clear_session_cookie(response)
    return response
