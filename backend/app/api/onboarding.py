from fastapi import APIRouter

from app.api.auth import CurrentUser
from app.schemas.onboarding import (
    ClearPauseRequest,
    ClearPauseResponse,
    ConsentRequest,
    ConsentText,
    ProfileRequest,
    ReadinessRequest,
    ReadinessResponse,
    StepResponse,
)
from app.tools.db_session import DbSession
from app.tools.onboarding import (
    clear_readiness_pause,
    get_consent_text,
    record_consent,
    save_profile,
    submit_readiness,
)

router = APIRouter(prefix="/onboarding")


@router.get("/consent")
def consent_text(user: CurrentUser) -> ConsentText:
    return get_consent_text()


@router.post("/consent")
def consent(body: ConsentRequest, user: CurrentUser, db: DbSession) -> StepResponse:
    return record_consent(db, user.id, body)


@router.post("/readiness")
def readiness(body: ReadinessRequest, user: CurrentUser, db: DbSession) -> ReadinessResponse:
    return submit_readiness(db, user.id, body)


@router.put("/profile")
def profile(body: ProfileRequest, user: CurrentUser, db: DbSession) -> StepResponse:
    return save_profile(db, user.id, body)


@router.post("/readiness/clear")
def clear_readiness(
    body: ClearPauseRequest, user: CurrentUser, db: DbSession
) -> ClearPauseResponse:
    return clear_readiness_pause(db, user.id, body)
