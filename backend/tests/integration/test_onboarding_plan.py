"""Spec 002 step 4: preview, confirm and current plan (Onboarding API tests 7 to 11)."""

from datetime import UTC, datetime
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import PlannedAction, User
from tests.integration.factories import (
    CSRF,
    freeze,
    make_profile,
    plan_session,
    sign_in,
)

PREVIEW = "/api/onboarding/plan/preview"
CONFIRM = "/api/onboarding/plan/confirm"
CURRENT = "/api/plan/current"
# Noon in Toronto. The range is Tuesday 22 to Sunday 27 December.
MONDAY = datetime(2026, 12, 21, 17, tzinfo=UTC)
TUESDAY = datetime(2026, 12, 22, 17, tzinfo=UTC)
# The range is the whole week, Monday 21 to Sunday 27 December.
SUNDAY = datetime(2026, 12, 20, 17, tzinfo=UTC)


def at_plan_step(
    db: Session,
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
    now: datetime = MONDAY,
    timezone: str = "America/Toronto",
    **profile: Any,
) -> None:
    freeze(monkeypatch, now)
    sign_in(db, client, onboarding_step="plan", timezone=timezone)
    user_id = db.scalars(select(User.id)).one()
    db.add(make_profile(user_id, **({"activities": ["walking", "yoga"]} | profile)))
    db.commit()


def confirm(client: TestClient, *sessions: dict[str, Any]) -> Any:
    return client.post(CONFIRM, headers=CSRF, json={"sessions": list(sessions)})


def saved_actions(db: Session) -> list[PlannedAction]:
    query = select(PlannedAction).order_by(PlannedAction.local_date)
    return list(db.scalars(query.execution_options(populate_existing=True)))


def saved_step(db: Session) -> str:
    query = select(User).execution_options(populate_existing=True)
    return db.scalars(query).one().onboarding_step


def assert_nothing_saved(db: Session) -> None:
    assert saved_actions(db) == []
    assert saved_step(db) == "plan"


def error_locs(response: Any) -> list[list[Any]]:
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"
    return [field["loc"] for field in response.json()["error"]["fields"]]


def test_preview_returns_the_template_and_saves_nothing(
    db: Session, client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    # More activities than sessions: the unscheduled one is still listed.
    activities = ["walking", "yoga", "Pickleball"]
    windows = {"4": {"start": "09:00", "end": "11:00"}}
    at_plan_step(db, client, monkeypatch, activities=activities, day_windows=windows)

    response = client.post(PREVIEW, headers=CSRF)

    assert response.status_code == 200
    assert response.json() == {
        "range": {"start": "2026-12-22", "end": "2026-12-27"},
        "activities": activities,
        "sessions": [
            plan_session("2026-12-23"),
            plan_session("2026-12-25", activity="yoga", window={"start": "09:00", "end": "11:00"}),
        ],
    }
    assert_nothing_saved(db)


@pytest.mark.parametrize(
    ("timezone", "start"),
    [("America/Toronto", "2026-12-22"), ("Pacific/Auckland", "2026-12-23")],
)
def test_today_is_the_date_in_the_users_time_zone(
    db: Session,
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
    timezone: str,
    start: str,
) -> None:
    at_plan_step(db, client, monkeypatch, timezone=timezone)

    assert client.post(PREVIEW, headers=CSRF).json()["range"]["start"] == start


def test_confirm_saves_exactly_the_submitted_sessions(
    db: Session, client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    at_plan_step(db, client, monkeypatch)
    # Out of order, on a day that isn't preferred, and above `realistic_minutes`.
    later = plan_session("2026-12-26", activity="yoga", planned_minutes=180)
    earlier = plan_session("2026-12-22", planned_minutes=5)

    response = confirm(client, later, earlier)

    assert response.status_code == 200
    body = response.json()
    assert body["plan_version"] == 1
    assert [
        {key: value for key, value in item.items() if key not in ("id", "status")}
        for item in body["sessions"]
    ] == [earlier, later]
    rows = saved_actions(db)
    assert [str(row.id) for row in rows] == [item["id"] for item in body["sessions"]]
    assert [(row.plan_version, row.status) for row in rows] == [(1, "planned")] * 2
    assert saved_step(db) == "complete"
    assert client.get(CURRENT).json() == body

    again = confirm(client, earlier)

    assert again.status_code == 409
    assert again.json()["error"]["current_step"] == "complete"
    assert len(saved_actions(db)) == 2


@pytest.mark.parametrize(
    ("sessions", "locs"),
    [
        ([], [["sessions"]]),
        (
            [plan_session("2026-12-23"), plan_session("2026-12-23")],
            [["sessions", 1, "local_date"]],
        ),
        ([plan_session("2026-12-28")], [["sessions", 0, "local_date"]]),
        ([plan_session("2026-12-23", activity="cycling")], [["sessions", 0, "activity"]]),
        ([plan_session("2026-12-23", activity="Yoga")], [["sessions", 0, "activity"]]),
        ([plan_session("2026-12-23", planned_minutes=4)], [["sessions", 0, "planned_minutes"]]),
        ([plan_session("2026-12-23", planned_minutes=181)], [["sessions", 0, "planned_minutes"]]),
        ([plan_session("2026-12-23", planned_minutes="20")], [["sessions", 0, "planned_minutes"]]),
        ([plan_session("2026-12-23", planned_minutes=20.0)], [["sessions", 0, "planned_minutes"]]),
        ([plan_session("2026-12-23T00:00:00")], [["sessions", 0, "local_date"]]),
        ([plan_session("1798000000")], [["sessions", 0, "local_date"]]),
        ([plan_session("2026-02-30")], [["sessions", 0, "local_date"]]),
        (
            [plan_session("2026-12-23", window={"start": "09:00", "end": "07:00"})],
            [["sessions", 0, "window"]],
        ),
        (
            [plan_session("2026-12-23"), plan_session("2026-12-28", activity="cycling")],
            [["sessions", 1, "local_date"], ["sessions", 1, "activity"]],
        ),
    ],
)
def test_invalid_plans_are_rejected_naming_the_session_and_field(
    db: Session,
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
    sessions: list[dict[str, Any]],
    locs: list[list[Any]],
) -> None:
    at_plan_step(db, client, monkeypatch)

    response = confirm(client, *sessions)

    assert error_locs(response) == [["body", *loc] for loc in locs]
    assert_nothing_saved(db)


def test_a_sixth_session_in_a_week_is_rejected(
    db: Session, client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    at_plan_step(db, client, monkeypatch, now=SUNDAY)
    # Latest first: the one flagged is the sixth by date, not by position.
    sessions = [plan_session(f"2026-12-{day}") for day in (26, 25, 24, 23, 22, 21)]

    response = confirm(client, *sessions)

    assert error_locs(response) == [["body", "sessions", 0, "local_date"]]
    assert_nothing_saved(db)


def test_a_fallback_only_walking_is_not_an_activity(
    db: Session, client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    at_plan_step(db, client, monkeypatch, activities=["yoga"], fallback_activity="walking")

    response = confirm(client, plan_session("2026-12-23"))

    assert error_locs(response) == [["body", "sessions", 0, "activity"]]


def test_a_date_before_tomorrow_is_stale_ahead_of_other_errors(
    db: Session, client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    at_plan_step(db, client, monkeypatch)
    previewed = plan_session("2026-12-22")
    freeze(monkeypatch, TUESDAY)

    response = confirm(client, previewed, plan_session("2026-12-23", activity="cycling"))

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "plan_stale"
    assert_nothing_saved(db)


@pytest.mark.parametrize("step", ["profile", "complete"])
def test_preview_and_confirm_need_the_plan_step(db: Session, client: TestClient, step: str) -> None:
    sign_in(db, client, onboarding_step=step)

    for response in (
        client.post(PREVIEW, headers=CSRF),
        confirm(client, plan_session("2026-12-23")),
    ):
        assert response.status_code == 409
        assert response.json()["error"]["current_step"] == step


def test_current_plan_needs_a_completed_onboarding(db: Session, client: TestClient) -> None:
    sign_in(db, client, onboarding_step="plan")

    response = client.get(CURRENT)

    assert response.status_code == 409
    assert response.json()["error"]["current_step"] == "plan"


@pytest.mark.parametrize(
    ("method", "url"), [("POST", PREVIEW), ("POST", CONFIRM), ("GET", CURRENT)]
)
def test_the_plan_routes_need_a_signed_in_user(client: TestClient, method: str, url: str) -> None:
    body = {"sessions": [plan_session("2026-12-23")]} if url == CONFIRM else None

    response = client.request(method, url, headers=CSRF, json=body)

    assert response.status_code == 401
