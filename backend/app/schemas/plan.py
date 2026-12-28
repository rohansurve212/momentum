"""Plan preview, confirm and current plan."""

import re
import uuid
from datetime import date
from typing import Annotated

from pydantic import BaseModel, BeforeValidator, Field, StrictInt

from app.schemas.onboarding import PlannedActionDraft


def _require_iso_date_text(value: object) -> object:
    # Pydantic would also read timestamps and datetimes as dates.
    if type(value) is date:
        return value
    if isinstance(value, str) and re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
        return value
    raise ValueError("Use a date as YYYY-MM-DD")


IsoDate = Annotated[date, BeforeValidator(_require_iso_date_text)]


class PlanRange(BaseModel):
    """First and last date a plan may cover, both inclusive."""

    start: date
    end: date


class PlanPreview(BaseModel):
    range: PlanRange
    # The user's full list, in their order, not only the scheduled ones.
    activities: list[str]
    sessions: list[PlannedActionDraft]


class ConfirmSession(PlannedActionDraft):
    """A draft as the user sends it back, possibly edited."""

    local_date: IsoDate
    planned_minutes: StrictInt = Field(ge=5, le=180)


class ConfirmPlanRequest(BaseModel):
    sessions: list[ConfirmSession] = Field(min_length=1)


class PlannedSession(PlannedActionDraft):
    """A saved session."""

    id: uuid.UUID
    status: str


class CurrentPlan(BaseModel):
    plan_version: int
    sessions: list[PlannedSession]


class FieldError(BaseModel):
    """One problem, in the shape of a validation error's `fields` entry."""

    loc: list[str | int]
    msg: str
