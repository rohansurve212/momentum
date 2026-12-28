"""Onboarding requests, responses and the domain types used by the plan template."""

import re
import unicodedata
from datetime import date, time
from typing import Annotated, Literal, Self
from zoneinfo import available_timezones

from pydantic import (
    AfterValidator,
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    StrictBool,
    StrictInt,
    ValidationInfo,
    field_serializer,
    field_validator,
    model_validator,
)

# No error message here may include the submitted value (spec 002's no-echo rule).

OnboardingStep = Literal["consent", "readiness", "profile", "plan", "complete"]
Goal = Literal["routine", "energy", "active_ageing", "keep_up_family", "less_stress"]

BUILT_IN_ACTIVITIES = {
    "walking": "Walking",
    "cycling": "Cycling",
    "yoga": "Yoga",
    "bodyweight": "Bodyweight exercises",
    "swimming": "Swimming",
    "dancing": "Dancing",
    "gardening": "Gardening",
    "stretching": "Stretching",
}
_BUILT_IN_SPELLINGS = frozenset(
    name.casefold() for pair in BUILT_IN_ACTIVITIES.items() for name in pair
)
_REALISTIC_MINUTES = (10, 15, 20, 30, 45)
# Read once: listing the zones walks the time zone database.
TIME_ZONES = frozenset(available_timezones())

Weekday = Annotated[int, Field(ge=0, le=6)]  # 0 = Monday
WeekdayKey = Annotated[str, Field(pattern=r"^[0-6]$")]


def _require_hh_mm_text(value: object) -> object:
    # Pydantic would also read numbers and strings with seconds or an offset as times.
    if isinstance(value, time):
        return value
    if isinstance(value, str) and re.fullmatch(r"[0-9]{2}:[0-9]{2}", value):
        return value
    raise ValueError("Use a time as HH:MM")


def _require_local_minutes(value: time) -> time:
    if value.tzinfo is not None:
        raise ValueError("Times must not carry a time zone")
    if value.second or value.microsecond:
        raise ValueError("Use a time as HH:MM")
    return value


LocalTime = Annotated[
    time, BeforeValidator(_require_hh_mm_text), AfterValidator(_require_local_minutes)
]


def _normalise_label(label: str) -> str:
    """NFC, with ordinary spaces trimmed and collapsed."""
    parts = unicodedata.normalize("NFC", label).split(" ")
    return " ".join(part for part in parts if part)


def _is_letter_or_digit(char: str) -> bool:
    category = unicodedata.category(char)
    return category.startswith("L") or category == "Nd"


def _is_label_character(char: str) -> bool:
    # Combining marks (M*) are needed by scripts such as Devanagari and Tamil.
    return char in " -" or _is_letter_or_digit(char) or unicodedata.category(char).startswith("M")


def _clean_activity(value: str) -> str:
    """A built-in key, or a cleaned custom label."""
    label = _normalise_label(value)
    if label in BUILT_IN_ACTIVITIES:
        return label
    if not 2 <= len(label) <= 30:
        raise ValueError("Use 2 to 30 characters")
    if not all(map(_is_label_character, label)):
        raise ValueError("Use only letters, digits, spaces and hyphens")
    if not any(map(_is_letter_or_digit, label)):
        raise ValueError("Include at least one letter or digit")
    if label.casefold() in _BUILT_IN_SPELLINGS:
        raise ValueError("This activity is built in: choose it from the list")
    return label


ActivityLabel = Annotated[str, AfterValidator(_clean_activity)]


class TimeWindow(BaseModel):
    """A local time of day. It cannot cross midnight."""

    model_config = ConfigDict(frozen=True)

    start: LocalTime
    end: LocalTime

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


class Fallback(BaseModel):
    activity: Annotated[str, AfterValidator(_normalise_label)]
    minutes: StrictInt = Field(default=10, ge=5, le=30)


class QuietHours(BaseModel):
    """Unlike a `TimeWindow`, may cross midnight."""

    start: LocalTime
    end: LocalTime

    @model_validator(mode="after")
    def _not_equal(self) -> Self:
        if self.start == self.end:
            raise ValueError("Start and end must be different")
        return self


class ProfileRequest(ProfileInput):
    """The whole profile step: what the template reads, plus the rest."""

    goal: Goal | None = None
    activities: list[ActivityLabel] = Field(min_length=1, max_length=8)
    preferred_days: list[Annotated[StrictInt, Field(ge=0, le=6)]] = Field(
        min_length=1, max_length=7
    )
    fallback: Fallback
    timezone: str
    quiet_hours: QuietHours

    @field_validator("preferred_days")
    @classmethod
    def _sorted_days(cls, value: list[int]) -> list[int]:
        return sorted(value)

    @field_validator("day_windows", mode="before")
    @classmethod
    def _known_day_keys(cls, value: object) -> object:
        # Checked first: a bad key would otherwise be repeated in the error's `loc`.
        if isinstance(value, dict) and not set(value) <= set("0123456"):
            raise ValueError("Days must be 0 to 6")
        return value

    @field_validator("realistic_minutes", mode="before")
    @classmethod
    def _integer_minutes(cls, value: object) -> object:
        if type(value) is not int or value not in _REALISTIC_MINUTES:
            raise ValueError("Choose 10, 15, 20, 30 or 45 minutes")
        return value

    # A field validator, so the error's `loc` names the field. `activities` is declared
    # earlier, and is missing from `info.data` if it was itself invalid.
    @field_validator("fallback")
    @classmethod
    def _known_fallback(cls, value: Fallback, info: ValidationInfo) -> Fallback:
        activities = info.data.get("activities")
        if activities is not None and value.activity not in [*activities, "walking"]:
            raise ValueError("Choose one of your activities, or walking")
        return value

    @field_validator("timezone")
    @classmethod
    def _known_time_zone(cls, value: str) -> str:
        if value not in TIME_ZONES:
            raise ValueError("Choose a valid time zone")
        return value


class PlannedActionDraft(BaseModel):
    """One proposed session, not yet saved."""

    model_config = ConfigDict(frozen=True)

    local_date: date
    activity: str
    planned_minutes: int = Field(ge=5, le=180)
    window: TimeWindow


class ConsentText(BaseModel):
    version: str
    text_markdown: str


class ConsentRequest(BaseModel):
    consent_version: str


class StepResponse(BaseModel):
    onboarding_step: OnboardingStep


class ReadinessRequest(BaseModel):
    # Health answers: used to decide on a pause, then dropped. Never stored or printed.
    answers: list[StrictBool] = Field(min_length=4, max_length=4, repr=False)


class ReadinessResponse(BaseModel):
    paused: bool
    onboarding_step: str


class ClearPauseRequest(BaseModel):
    confirmed: StrictBool

    @field_validator("confirmed")
    @classmethod
    def _must_confirm(cls, value: bool) -> bool:
        if not value:
            raise ValueError("Confirmation is required")
        return value


class ClearPauseResponse(BaseModel):
    paused: bool
