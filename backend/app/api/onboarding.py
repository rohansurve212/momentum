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
from app.schemas.plan import ConfirmPlanRequest, CurrentPlan, PlanPreview
from app.tools.db_session import DbSession
from app.tools.onboarding import (
    clear_readiness_pause,
    confirm_first_plan,
    get_consent_text,
    preview_first_plan,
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


@router.post("/plan/preview")
def plan_preview(user: CurrentUser, db: DbSession) -> PlanPreview:
    return preview_first_plan(db, user.id)


@router.post("/plan/confirm")
def plan_confirm(body: ConfirmPlanRequest, user: CurrentUser, db: DbSession) -> CurrentPlan:
    return confirm_first_plan(db, user.id, body)
