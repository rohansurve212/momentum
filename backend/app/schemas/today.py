"""What the today view returns (spec 004)."""

import uuid
from datetime import date

from pydantic import BaseModel

from app.schemas.onboarding import TimeWindow
from app.schemas.policy import (
    ActivityOffer,
    Offer,
    PlannedActionStatus,
    PolicyAction,
    ReasonCode,
)


class PlannedToday(BaseModel):
    id: uuid.UUID
    activity: str
    planned_minutes: int
    window: TimeWindow
    status: PlannedActionStatus


class TodayDecision(BaseModel):
    action: PolicyAction
    reason_code: ReasonCode
    offer: Offer | None


class WeekItem(BaseModel):
    id: uuid.UUID
    local_date: date
    activity: str
    planned_minutes: int
    status: PlannedActionStatus


class NextSession(BaseModel):
    local_date: date
    activity: str


class TodayView(BaseModel):
    local_date: date
    today: PlannedToday | None
    decision: TodayDecision
    # The user's plan B.
    fallback: ActivityOffer
    is_paused: bool
    this_week: list[WeekItem]
    next_session: NextSession | None
    can_plan_next_week: bool
