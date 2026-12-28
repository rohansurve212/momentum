from fastapi import APIRouter

from app.api.auth import CurrentUser
from app.schemas.plan import CurrentPlan
from app.tools.db_session import DbSession
from app.tools.onboarding import get_current_plan

router = APIRouter(prefix="/plan")


@router.get("/current")
def current_plan(user: CurrentUser, db: DbSession) -> CurrentPlan:
    return get_current_plan(db, user.id)
