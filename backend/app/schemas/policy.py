"""What the decision policy reads and returns (spec 003). Pydantic and stdlib only."""

import uuid
from datetime import date, time
from typing import Annotated, Literal, Self

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    field_serializer,
    model_validator,
)

PlannedActionStatus = Literal[
    "planned", "done", "shortened", "rescheduled", "rest", "skipped", "unknown"
]
CheckinResponse = Literal["done", "shorter", "later", "rest", "not_now"]
PolicyAction = Literal[
    "pause", "no_action", "offer_shorter", "offer_reschedule", "offer_restart", "remind_plan"
]
ReasonCode = Literal[
    "paused",
    "nothing_planned",
    "done_today",
    "rest_today",
    "not_now_try_plan_b",
    "not_now_try_later",
    "not_now_end_of_day",
    "restart_after_miss",
    "planned_today",
]


def _require_local_minutes(value: time) -> time:
    # Rejected, not truncated: inputs that differ must never hash the same.
    if value.tzinfo is not None:
        raise ValueError("Times must not carry a time zone")
    if value.second or value.microsecond:
        raise ValueError("Times must be whole minutes")
    return value


LocalMinute = Annotated[time, AfterValidator(_require_local_minutes)]


class _PolicyModel(BaseModel):
    model_config = ConfigDict(frozen=True, strict=True, extra="forbid", hide_input_in_errors=True)


class TodayAction(_PolicyModel):
    """Today's effective planned action (spec 004)."""

    id: uuid.UUID
    activity: str
    planned_minutes: int = Field(ge=5, le=180)
    window_start: LocalMinute
    window_end: LocalMinute
    status: PlannedActionStatus

    @model_validator(mode="after")
    def _end_after_start(self) -> Self:
        if self.window_end <= self.window_start:
            raise ValueError("End must be after start")
        return self

    @field_serializer("window_start", "window_end", when_used="json")
    def _as_hh_mm(self, value: time) -> str:
        return value.strftime("%H:%M")


class PolicyInputs(_PolicyModel):
    local_date: date
    local_time: LocalMinute
    paused: bool
    today: TodayAction | None
    last_response_today: CheckinResponse | None
    previous_status: PlannedActionStatus | None
    fallback_activity: str
    fallback_minutes: int = Field(ge=5, le=30)

    @field_serializer("local_time", when_used="json")
    def _as_hh_mm(self, value: time) -> str:
        return value.strftime("%H:%M")


class ActivityOffer(_PolicyModel):
    activity: str
    minutes: int = Field(ge=5, le=180)


class RescheduleOffer(_PolicyModel):
    earliest_start: LocalMinute

    @field_serializer("earliest_start", when_used="json")
    def _as_hh_mm(self, value: time) -> str:
        return value.strftime("%H:%M")


Offer = ActivityOffer | RescheduleOffer

# The offer shape each action requires; actions not listed take none.
_OFFER_TYPES: dict[str, type[Offer]] = {
    "offer_shorter": ActivityOffer,
    "offer_restart": ActivityOffer,
    "offer_reschedule": RescheduleOffer,
}


class PolicyDecision(_PolicyModel):
    action: PolicyAction
    reason_code: ReasonCode
    offer: Offer | None
    policy_version: str

    @model_validator(mode="after")
    def _offer_matches_action(self) -> Self:
        expected = _OFFER_TYPES.get(self.action, type(None))
        if not isinstance(self.offer, expected):
            raise ValueError("The offer does not match the action")
        return self
