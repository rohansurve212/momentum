"""Builders for unit tests."""

import uuid
from datetime import date, time

from app.schemas.onboarding import ProfileInput, TimeWindow
from app.schemas.policy import PolicyInputs, TodayAction


def make_window(start: str = "07:00", end: str = "09:00") -> TimeWindow:
    return TimeWindow(start=time.fromisoformat(start), end=time.fromisoformat(end))


def make_profile(**overrides: object) -> ProfileInput:
    values: dict[str, object] = {
        "activities": ["walking", "yoga"],
        "preferred_days": [0, 2, 4],
        "default_window": make_window(),
        "day_windows": {},
        "realistic_minutes": 20,
    }
    return ProfileInput.model_validate(values | overrides)


def profile_values(**overrides: object) -> dict[str, object]:
    """Valid input for `ProfileRequest`."""
    values: dict[str, object] = {
        "goal": None,
        "activities": ["walking"],
        "preferred_days": [0, 2, 4],
        "default_window": {"start": "07:00", "end": "09:00"},
        "day_windows": {},
        "realistic_minutes": 20,
        "fallback": {"activity": "walking", "minutes": 10},
        "timezone": "America/Toronto",
        "quiet_hours": {"start": "21:00", "end": "07:00"},
    }
    return values | overrides


def make_today_action(**overrides: object) -> TodayAction:
    values: dict[str, object] = {
        "id": uuid.UUID(int=1),
        "activity": "yoga",
        "planned_minutes": 20,
        "window_start": time(7),
        "window_end": time(9),
        "status": "planned",
    }
    return TodayAction.model_validate(values | overrides)


def make_policy_inputs(**overrides: object) -> PolicyInputs:
    values: dict[str, object] = {
        "local_date": date(2027, 1, 4),
        "local_time": time(12),
        "paused": False,
        "today": make_today_action(),
        "last_response_today": None,
        "previous_status": None,
        "fallback_activity": "walking",
        "fallback_minutes": 10,
    }
    return PolicyInputs.model_validate(values | overrides)
