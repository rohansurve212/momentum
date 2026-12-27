"""Builders for unit tests."""

from datetime import time

from app.schemas.onboarding import ProfileInput, TimeWindow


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
