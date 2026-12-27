"""Spec 002 step 4: the plan template."""

from datetime import date

import pytest

from app.policy.plan_template import build_first_plan, first_plan_range
from app.schemas.onboarding import ProfileInput

from .factories import make_profile, make_window

Row = tuple[str, str, str, int, str, str]


def plan_rows(profile: ProfileInput, today_local: date) -> list[Row]:
    """(date, weekday, activity, minutes, window start, window end) per session."""
    return [
        (
            draft.local_date.isoformat(),
            draft.local_date.strftime("%a"),
            draft.activity,
            draft.planned_minutes,
            draft.window.start.strftime("%H:%M"),
            draft.window.end.strftime("%H:%M"),
        )
        for draft in build_first_plan(profile, today_local)
    ]


def test_saturday_extends_the_range_a_week() -> None:
    profile = make_profile(preferred_days=[0, 2, 4, 6])

    assert plan_rows(profile, date(2027, 1, 2)) == [
        ("2027-01-03", "Sun", "walking", 20, "07:00", "09:00"),
        ("2027-01-04", "Mon", "yoga", 20, "07:00", "09:00"),
        ("2027-01-06", "Wed", "walking", 20, "07:00", "09:00"),
        ("2027-01-08", "Fri", "yoga", 20, "07:00", "09:00"),
        ("2027-01-10", "Sun", "walking", 20, "07:00", "09:00"),
    ]


def test_all_seven_days_are_capped_at_five_per_week() -> None:
    profile = make_profile(
        activities=["walking", "cycling", "yoga"],
        preferred_days=[0, 1, 2, 3, 4, 5, 6],
        realistic_minutes=30,
    )

    assert plan_rows(profile, date(2027, 1, 8)) == [
        ("2027-01-09", "Sat", "walking", 30, "07:00", "09:00"),
        ("2027-01-10", "Sun", "cycling", 30, "07:00", "09:00"),
        ("2027-01-11", "Mon", "yoga", 30, "07:00", "09:00"),
        ("2027-01-12", "Tue", "walking", 30, "07:00", "09:00"),
        ("2027-01-13", "Wed", "cycling", 30, "07:00", "09:00"),
        ("2027-01-14", "Thu", "yoga", 30, "07:00", "09:00"),
        ("2027-01-15", "Fri", "walking", 30, "07:00", "09:00"),
    ]


def test_a_single_activity_fills_every_session() -> None:
    profile = make_profile(
        activities=["swimming"],
        preferred_days=[1, 3],
        default_window=make_window("18:00", "20:00"),
        realistic_minutes=45,
    )

    assert plan_rows(profile, date(2027, 1, 17)) == [
        ("2027-01-19", "Tue", "swimming", 45, "18:00", "20:00"),
        ("2027-01-21", "Thu", "swimming", 45, "18:00", "20:00"),
    ]


def test_a_day_override_replaces_the_default_window() -> None:
    profile = make_profile(
        preferred_days=[2, 5],
        day_windows={"5": make_window("09:00", "11:00")},
        realistic_minutes=15,
    )

    assert plan_rows(profile, date(2027, 1, 25)) == [
        ("2027-01-27", "Wed", "walking", 15, "07:00", "09:00"),
        ("2027-01-30", "Sat", "yoga", 15, "09:00", "11:00"),
    ]


def test_a_single_preferred_day() -> None:
    profile = make_profile(
        activities=["walking", "dancing"],
        preferred_days=[5],
        default_window=make_window("12:00", "13:30"),
        realistic_minutes=10,
    )

    assert plan_rows(profile, date(2027, 2, 5)) == [
        ("2027-02-06", "Sat", "walking", 10, "12:00", "13:30"),
        ("2027-02-13", "Sat", "dancing", 10, "12:00", "13:30"),
    ]


def test_thursday_with_only_monday_preferred_extends_the_range() -> None:
    profile = make_profile(activities=["cycling", "walking"], preferred_days=[0])

    assert plan_rows(profile, date(2027, 2, 11)) == [
        ("2027-02-15", "Mon", "cycling", 20, "07:00", "09:00"),
    ]


# Spec 002's range table. Every day is preferred, so rule 4 never applies.
@pytest.mark.parametrize(
    ("today_local", "start", "end"),
    [
        pytest.param(date(2027, 1, 3), date(2027, 1, 4), date(2027, 1, 10), id="sunday"),
        pytest.param(date(2027, 1, 4), date(2027, 1, 5), date(2027, 1, 10), id="monday"),
        pytest.param(date(2027, 1, 7), date(2027, 1, 8), date(2027, 1, 10), id="thursday"),
        pytest.param(date(2027, 1, 8), date(2027, 1, 9), date(2027, 1, 17), id="friday"),
        pytest.param(date(2027, 1, 9), date(2027, 1, 10), date(2027, 1, 17), id="saturday"),
    ],
)
def test_range_examples(today_local: date, start: date, end: date) -> None:
    assert first_plan_range(today_local, [0, 1, 2, 3, 4, 5, 6]) == (start, end)
