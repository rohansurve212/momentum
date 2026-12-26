from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response

from app.api.cookies import SESSION_COOKIE, clear_session_cookie, set_session_cookie
from app.api.errors import NotAuthenticated
from app.schemas.auth import MeResponse, SessionUser
from app.tools.auth import delete_session, get_user_for_session, is_user_paused
from app.tools.db_session import DbSession

router = APIRouter()


def current_user(request: Request, response: Response, db: DbSession) -> SessionUser:
    token = request.cookies.get(SESSION_COOKIE)
    found = get_user_for_session(db, token) if token else None
    if token is None or found is None:
        raise NotAuthenticated
    # Read by the error log, which records the user id and nothing else.
    request.state.user_id = found.user.id
    if found.refreshed:
        set_session_cookie(response, token)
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
