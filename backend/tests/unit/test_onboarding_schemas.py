"""Spec 002: the invariants the plan template relies on."""

from datetime import UTC, time

import pytest
from pydantic import ValidationError

from app.schemas.onboarding import TimeWindow

from .factories import make_profile, make_window


@pytest.mark.parametrize(
    "overrides",
    [
        {"activities": []},
        {"activities": [f"activity {n}" for n in range(9)]},
        {"activities": ["Yoga", "yoga"]},
        {"preferred_days": []},
        {"preferred_days": [1, 1]},
        {"preferred_days": [7]},
        {"day_windows": {"7": {"start": "07:00", "end": "09:00"}}},
        {"realistic_minutes": 25},
    ],
)
def test_invalid_profiles_are_rejected(overrides: dict[str, object]) -> None:
    with pytest.raises(ValidationError):
        make_profile(**overrides)


@pytest.mark.parametrize(
    ("start", "end"),
    [(time(9), time(9)), (time(21), time(7)), (time(7, tzinfo=UTC), time(9, tzinfo=UTC))],
)
def test_invalid_windows_are_rejected(start: time, end: time) -> None:
    with pytest.raises(ValidationError):
        TimeWindow(start=start, end=end)


def test_windows_serialize_as_hh_mm() -> None:
    assert make_window("07:05", "09:00").model_dump(mode="json") == {
        "start": "07:05",
        "end": "09:00",
    }
