from fastapi import APIRouter

from app.api.auth import CurrentUser
from app.schemas.today import TodayView
from app.tools.db_session import DbSession
from app.tools.today import get_today

router = APIRouter()


@router.get("/today")
def today(user: CurrentUser, db: DbSession) -> TodayView:
    return get_today(db, user.id)
