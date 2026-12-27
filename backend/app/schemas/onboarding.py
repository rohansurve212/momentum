"""Onboarding domain types used by the plan template."""

from datetime import date, time
from typing import Annotated, Literal, Self

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_serializer,
    field_validator,
    model_validator,
)

Weekday = Annotated[int, Field(ge=0, le=6)]  # 0 = Monday
WeekdayKey = Annotated[str, Field(pattern=r"^[0-6]$")]


class TimeWindow(BaseModel):
    """A local time of day. It cannot cross midnight."""

    model_config = ConfigDict(frozen=True)

    start: time
    end: time

    @field_validator("start", "end")
    @classmethod
    def _local_time(cls, value: time) -> time:
        if value.tzinfo is not None:
            raise ValueError("Times must not carry a time zone")
        return value

    @model_validator(mode="after")
    def _end_after_start(self) -> Self:
        if self.end <= self.start:
            raise ValueError("End must be after start")
        return self

    @field_serializer("start", "end", when_used="json")
    def _as_hh_mm(self, value: time) -> str:
        return value.strftime("%H:%M")


class ProfileInput(BaseModel):
    """What the plan template reads from a profile."""

    model_config = ConfigDict(frozen=True)

    activities: list[str] = Field(min_length=1, max_length=8)
    preferred_days: list[Weekday] = Field(min_length=1, max_length=7)
    default_window: TimeWindow
    day_windows: dict[WeekdayKey, TimeWindow] = Field(default_factory=dict)
    realistic_minutes: Literal[10, 15, 20, 30, 45]

    @field_validator("activities")
    @classmethod
    def _unique_activities(cls, value: list[str]) -> list[str]:
        if len({item.casefold() for item in value}) != len(value):
            raise ValueError("Activities must be unique")
        return value

    @field_validator("preferred_days")
    @classmethod
    def _unique_days(cls, value: list[int]) -> list[int]:
        if len(set(value)) != len(value):
            raise ValueError("Preferred days must be unique")
        return value


class PlannedActionDraft(BaseModel):
    """One proposed session, not yet saved."""

    model_config = ConfigDict(frozen=True)

    local_date: date
    activity: str
    planned_minutes: int
    window: TimeWindow
