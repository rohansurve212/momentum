"""Spec 002: the invariants the plan template relies on."""

import unicodedata
from datetime import UTC, time

import pytest
from pydantic import ValidationError

from app.schemas.onboarding import PlannedActionDraft, ProfileRequest, TimeWindow

from .factories import make_profile, make_window, profile_values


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


@pytest.mark.parametrize("value", ["07:00:00", "07:00Z", "7:00", "0700", 25200, time(7, 0, 30)])
def test_times_are_hh_mm_only(value: object) -> None:
    with pytest.raises(ValidationError):
        TimeWindow.model_validate({"start": value, "end": "09:00"})


@pytest.mark.parametrize(
    ("submitted", "cleaned"),
    [
        ("  Tai   Chi ", "Tai Chi"),
        ("yoga", "yoga"),
        (" yoga ", "yoga"),
        ("योग", "योग"),
        ("தமிழ்", "தமிழ்"),
        (unicodedata.normalize("NFD", "Pilates é"), "Pilates é"),
        ("5-a-side", "5-a-side"),
        ("ab", "ab"),
        ("a" * 30, "a" * 30),
    ],
)
def test_activity_labels_are_cleaned(submitted: str, cleaned: str) -> None:
    profile = ProfileRequest.model_validate(profile_values(activities=[submitted]))

    assert profile.activities == [cleaned]


@pytest.mark.parametrize(
    "label",
    [
        "a",
        "a" * 31,
        "Tai\tChi",
        "Golf\n",
        "Tai\u00a0Chi",
        "rock_climbing",
        "--",
        "²½",
        "Yoga",
        "WALKING",
        "Bodyweight  exercises",
    ],
)
def test_invalid_activity_labels_are_rejected(label: str) -> None:
    with pytest.raises(ValidationError):
        ProfileRequest.model_validate(profile_values(activities=[label]))


def test_labels_are_compared_after_cleaning() -> None:
    with pytest.raises(ValidationError):
        ProfileRequest.model_validate(profile_values(activities=["Tai Chi", " tai   chi"]))


@pytest.mark.parametrize("zone", ["America/Toronto", "UTC", "Asia/Kolkata"])
def test_known_time_zones_are_accepted(zone: str) -> None:
    assert ProfileRequest.model_validate(profile_values(timezone=zone)).timezone == zone


@pytest.mark.parametrize(
    "zone", ["america/toronto", "America", "", "../etc/passwd", "Mars/Olympus"]
)
def test_unknown_time_zones_are_rejected(zone: str) -> None:
    with pytest.raises(ValidationError):
        ProfileRequest.model_validate(profile_values(timezone=zone))


def test_omitted_optional_fields_take_their_defaults() -> None:
    values = profile_values(fallback={"activity": "walking"})
    del values["goal"], values["day_windows"]

    profile = ProfileRequest.model_validate(values)

    assert (profile.goal, profile.day_windows, profile.fallback.minutes) == (None, {}, 10)


@pytest.mark.parametrize(("minutes", "valid"), [(4, False), (5, True), (180, True), (181, False)])
def test_drafts_allow_5_to_180_minutes(minutes: int, valid: bool) -> None:
    values = {
        "local_date": "2026-12-22",
        "activity": "walking",
        "planned_minutes": minutes,
        "window": make_window("07:00", "08:00"),
    }

    if valid:
        assert PlannedActionDraft.model_validate(values).planned_minutes == minutes
    else:
        with pytest.raises(ValidationError):
            PlannedActionDraft.model_validate(values)
