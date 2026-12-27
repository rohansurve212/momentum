"""Spec 002 step 4: plan template properties over valid profiles."""

from collections import Counter
from datetime import date, time, timedelta

from hypothesis import given
from hypothesis import strategies as st

from app.policy.plan_template import build_first_plan, first_plan_range
from app.schemas.onboarding import PlannedActionDraft, ProfileInput, TimeWindow

minute_of_day = st.integers(min_value=0, max_value=24 * 60 - 1)


def _window(minutes: list[int]) -> TimeWindow:
    start, end = sorted(minutes)
    return TimeWindow(start=time(*divmod(start, 60)), end=time(*divmod(end, 60)))


windows = st.lists(minute_of_day, min_size=2, max_size=2, unique=True).map(_window)

profiles = st.builds(
    ProfileInput,
    activities=st.lists(
        st.text(alphabet="abcdefgh ", min_size=2, max_size=30),
        min_size=1,
        max_size=8,
        unique_by=str.casefold,
    ),
    preferred_days=st.lists(st.integers(0, 6), min_size=1, max_size=7, unique=True),
    default_window=windows,
    day_windows=st.dictionaries(st.sampled_from("0123456"), windows),
    realistic_minutes=st.sampled_from([10, 15, 20, 30, 45]),
)

# Bounded so that adding a few weeks cannot overflow `date`.
todays = st.dates(min_value=date(2000, 1, 1), max_value=date(2100, 12, 31))


def week_of(day: date) -> date:
    return day - timedelta(days=day.weekday())


def dates_of(plan: list[PlannedActionDraft]) -> list[date]:
    return [draft.local_date for draft in plan]


@given(profiles, todays)
def test_the_plan_is_never_empty(profile: ProfileInput, today: date) -> None:
    assert build_first_plan(profile, today)


@given(profiles, todays)
def test_minutes_are_always_realistic_minutes(profile: ProfileInput, today: date) -> None:
    plan = build_first_plan(profile, today)

    assert all(draft.planned_minutes == profile.realistic_minutes for draft in plan)


@given(profiles, todays)
def test_activities_come_from_the_users_list(profile: ProfileInput, today: date) -> None:
    plan = build_first_plan(profile, today)

    assert all(draft.activity in profile.activities for draft in plan)


@given(profiles, todays)
def test_dates_are_in_range_and_preferred(profile: ProfileInput, today: date) -> None:
    start, end = first_plan_range(today, profile.preferred_days)

    for day in dates_of(build_first_plan(profile, today)):
        assert start <= day <= end
        assert day.weekday() in profile.preferred_days


@given(profiles, todays)
def test_dates_are_unique_and_ascending(profile: ProfileInput, today: date) -> None:
    dates = dates_of(build_first_plan(profile, today))

    assert dates == sorted(set(dates))


@given(profiles, todays)
def test_at_most_five_sessions_per_week(profile: ProfileInput, today: date) -> None:
    per_week = Counter(week_of(day) for day in dates_of(build_first_plan(profile, today)))

    assert max(per_week.values(), default=0) <= 5


@given(profiles, todays)
def test_the_same_input_gives_the_same_output(profile: ProfileInput, today: date) -> None:
    copy = profile.model_copy(deep=True)

    assert build_first_plan(profile, today) == build_first_plan(copy, today)


@given(profiles, todays)
def test_a_preferred_day_is_only_left_out_by_the_weekly_cap(
    profile: ProfileInput, today: date
) -> None:
    start, end = first_plan_range(today, profile.preferred_days)
    planned = dates_of(build_first_plan(profile, today))

    for offset in range((end - start).days + 1):
        day = start + timedelta(days=offset)
        if day.weekday() in profile.preferred_days and day not in planned:
            earlier = [d for d in planned if week_of(d) == week_of(day) and d < day]
            assert len(earlier) == 5
