"""The first-week plan template (spec 002, step 4). Pure functions."""

from collections import Counter
from datetime import date, timedelta

from app.schemas.onboarding import PlannedActionDraft, ProfileInput

_MIN_RANGE_DAYS = 3
_MAX_SESSIONS_PER_WEEK = 5
_ONE_WEEK = timedelta(days=7)


def first_plan_range(today_local: date, preferred_days: list[int]) -> tuple[date, date]:
    """First and last date the plan covers, both inclusive."""
    start = today_local + timedelta(days=1)
    end = start + timedelta(days=6 - start.weekday())  # first Sunday on or after start
    if (end - start).days + 1 < _MIN_RANGE_DAYS:
        end += _ONE_WEEK
    if not _preferred_dates(start, end, preferred_days):
        end += _ONE_WEEK
    return start, end


def build_first_plan(profile: ProfileInput, today_local: date) -> list[PlannedActionDraft]:
    """One session per chosen date, in ascending date order."""
    start, end = first_plan_range(today_local, profile.preferred_days)
    dates = _cap_per_week(_preferred_dates(start, end, profile.preferred_days))
    return [
        PlannedActionDraft(
            local_date=day,
            activity=profile.activities[index % len(profile.activities)],
            planned_minutes=profile.realistic_minutes,
            window=profile.day_windows.get(str(day.weekday()), profile.default_window),
        )
        for index, day in enumerate(dates)
    ]


def _preferred_dates(start: date, end: date, preferred_days: list[int]) -> list[date]:
    days = (start + timedelta(days=offset) for offset in range((end - start).days + 1))
    return [day for day in days if day.weekday() in preferred_days]


def _cap_per_week(dates: list[date]) -> list[date]:
    """Keep the earliest dates of each Monday-Sunday week. `dates` must be ascending."""
    used: Counter[date] = Counter()
    kept: list[date] = []
    for day in dates:
        monday = day - timedelta(days=day.weekday())
        if used[monday] < _MAX_SESSIONS_PER_WEEK:
            used[monday] += 1
            kept.append(day)
    return kept
