"""Spec 002 step 3: the profile endpoint (Onboarding API tests 5 and 6)."""

from datetime import time
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Profile, User
from tests.integration.factories import CSRF, profile_body, sign_in

PROFILE = "/api/onboarding/profile"
SECRET = "zz-private-value"
WINDOW = {"start": "07:00", "end": "09:00"}


def put(client: TestClient, body: dict[str, Any]) -> Any:
    return client.put(PROFILE, headers=CSRF, json=body)


def saved_user(db: Session) -> User:
    return db.scalars(select(User).execution_options(populate_existing=True)).one()


def saved_profiles(db: Session) -> list[Profile]:
    return list(db.scalars(select(Profile).execution_options(populate_existing=True)))


def assert_nothing_saved(db: Session) -> None:
    assert saved_profiles(db) == []
    user = saved_user(db)
    assert (user.onboarding_step, user.timezone, user.quiet_hours_start) == ("profile", None, None)


@pytest.mark.parametrize(
    ("overrides", "loc"),
    [
        ({"goal": "get_huge"}, ["goal"]),
        ({"activities": []}, ["activities"]),
        ({"activities": [f"activity {n}" for n in range(9)]}, ["activities"]),
        ({"activities": ["Golf", "golf"]}, ["activities"]),
        ({"activities": ["walking", "no_underscores"]}, ["activities", 1]),
        ({"activities": ["Walking"]}, ["activities", 0]),
        ({"preferred_days": [1, 1]}, ["preferred_days"]),
        ({"preferred_days": [7]}, ["preferred_days", 0]),
        ({"preferred_days": ["1"]}, ["preferred_days", 0]),
        ({"preferred_days": [True]}, ["preferred_days", 0]),
        ({"day_windows": {"7": WINDOW}}, ["day_windows"]),
        ({"day_windows": None}, ["day_windows"]),
        ({"day_windows": {"1": {"start": "09:00", "end": "07:00"}}}, ["day_windows", "1"]),
        ({"default_window": {"start": "09:00", "end": "07:00"}}, ["default_window"]),
        ({"default_window": {"start": "07:00:00", "end": "09:00"}}, ["default_window", "start"]),
        ({"realistic_minutes": 25}, ["realistic_minutes"]),
        ({"realistic_minutes": "20"}, ["realistic_minutes"]),
        ({"realistic_minutes": 20.0}, ["realistic_minutes"]),
        ({"fallback": {"activity": "cycling"}}, ["fallback"]),
        ({"fallback": {"activity": "pickleball"}}, ["fallback"]),
        ({"fallback": {"activity": "walking", "minutes": 4}}, ["fallback", "minutes"]),
        ({"fallback": {"activity": "walking", "minutes": 31}}, ["fallback", "minutes"]),
        ({"fallback": {"activity": "walking", "minutes": "10"}}, ["fallback", "minutes"]),
        ({"timezone": "Mars/Olympus"}, ["timezone"]),
        ({"quiet_hours": {"start": "21:00", "end": "21:00"}}, ["quiet_hours"]),
    ],
)
def test_invalid_profiles_are_rejected_naming_the_field(
    db: Session, client: TestClient, overrides: dict[str, Any], loc: list[Any]
) -> None:
    sign_in(db, client, onboarding_step="profile")

    response = put(client, profile_body(**overrides))

    assert response.status_code == 422
    assert [field["loc"] for field in response.json()["error"]["fields"]] == [["body", *loc]]
    assert_nothing_saved(db)


@pytest.mark.parametrize("field", list(profile_body()))
def test_only_the_optional_fields_may_be_omitted(
    db: Session, client: TestClient, field: str
) -> None:
    sign_in(db, client, onboarding_step="profile")
    body = profile_body()
    del body[field]

    response = put(client, body)

    assert response.status_code == (200 if field in {"goal", "day_windows"} else 422)


@pytest.mark.parametrize(
    "overrides",
    [
        {"goal": SECRET},
        {"activities": [f"{SECRET}!"]},
        {"preferred_days": [SECRET]},
        {"default_window": {"start": SECRET, "end": "09:00"}},
        {"day_windows": {SECRET: WINDOW}},
        {"day_windows": {SECRET: SECRET}},
        {"realistic_minutes": SECRET},
        {"fallback": {"activity": SECRET}},
        {"fallback": {"activity": "walking", "minutes": SECRET}},
        {"timezone": SECRET},
        {"quiet_hours": {"start": SECRET, "end": "07:00"}},
    ],
)
def test_rejected_values_are_not_echoed(
    db: Session, client: TestClient, overrides: dict[str, Any]
) -> None:
    sign_in(db, client, onboarding_step="profile")

    response = put(client, profile_body(**overrides))

    assert response.status_code == 422
    assert SECRET not in response.text


def test_a_valid_profile_is_saved_and_moves_to_plan(db: Session, client: TestClient) -> None:
    sign_in(db, client, onboarding_step="profile")
    body = profile_body(
        activities=["walking", "yoga", "  Pickle   ball "],
        preferred_days=[4, 0, 2],
        fallback={"activity": "Pickle  ball", "minutes": 15},
    )

    response = put(client, body)

    assert response.status_code == 200
    assert response.json() == {"onboarding_step": "plan"}
    [profile] = saved_profiles(db)
    assert profile.goal == "energy"
    assert profile.activities == ["walking", "yoga", "Pickle ball"]
    assert profile.preferred_days == [0, 2, 4]
    assert (profile.default_window_start, profile.default_window_end) == (time(7), time(9))
    assert profile.day_windows == {"5": {"start": "09:00", "end": "11:00"}}
    assert profile.realistic_minutes == 20
    assert (profile.fallback_activity, profile.fallback_minutes) == ("Pickle ball", 15)
    assert profile.weekly_change_rule == "no_increase_below_60pct"
    user = saved_user(db)
    assert user.onboarding_step == "plan"
    assert user.timezone == "America/Toronto"
    assert (user.quiet_hours_start, user.quiet_hours_end) == (time(21), time(7))


@pytest.mark.parametrize("step", ["consent", "readiness", "plan", "complete"])
def test_saving_at_another_step_is_rejected(db: Session, client: TestClient, step: str) -> None:
    sign_in(db, client, onboarding_step=step)

    response = put(client, profile_body())

    assert response.status_code == 409
    assert response.json()["error"]["current_step"] == step
    assert saved_profiles(db) == []


def test_saving_twice_is_rejected(db: Session, client: TestClient) -> None:
    sign_in(db, client, onboarding_step="profile")
    assert put(client, profile_body()).status_code == 200

    response = put(client, profile_body())

    assert response.json()["error"]["code"] == "wrong_step"
    assert len(saved_profiles(db)) == 1


def test_signed_out_requests_are_rejected(client: TestClient) -> None:
    response = put(client, profile_body())

    assert response.status_code == 401
