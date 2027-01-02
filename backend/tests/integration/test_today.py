"""Spec 004: `GET /api/today` (backend tests 1, 2, 9 for the today view, and 10)."""

import hashlib
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Decision, PlannedAction
from app.policy.decide import POLICY_VERSION
from tests.integration.factories import (
    freeze,
    make_action,
    make_checkin,
    make_pause,
    sign_in,
    sign_in_completed,
)

TODAY_URL = "/api/today"
# Thursday 31 December 2026, noon in Toronto. The week is 28 December to 3 January.
NOON = datetime(2026, 12, 31, 17, tzinfo=UTC)


def get_today(client: TestClient) -> dict[str, Any]:
    response = client.get(TODAY_URL)
    assert response.status_code == 200
    return response.json()


def add(db: Session, *rows: PlannedAction) -> None:
    db.add_all(rows)
    db.commit()


def reload(db: Session, row: PlannedAction) -> PlannedAction:
    db.refresh(row)
    return row


def decisions(db: Session) -> list[Decision]:
    query = select(Decision).order_by(Decision.created_at)
    return list(db.scalars(query.execution_options(populate_existing=True)))


def test_the_full_payload(db: Session, client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    freeze(monkeypatch, NOON)
    user_id = sign_in_completed(db, client)
    last_week = make_action(user_id, "2026-12-27")
    tuesday = make_action(user_id, "2026-12-29", activity="yoga")
    today = make_action(user_id, "2026-12-31")
    saturday = make_action(user_id, "2027-01-02", activity="yoga")
    add(db, saturday, today, tuesday, last_week)

    def week_item(row: PlannedAction, local_date: str, activity: str, status: str) -> Any:
        return {
            "id": str(row.id),
            "local_date": local_date,
            "activity": activity,
            "planned_minutes": 20,
            "status": status,
        }

    assert get_today(client) == {
        "local_date": "2026-12-31",
        "today": {
            "id": str(today.id),
            "activity": "walking",
            "planned_minutes": 20,
            "window": {"start": "07:00", "end": "09:00"},
            "status": "planned",
        },
        "decision": {
            "action": "offer_restart",
            "reason_code": "restart_after_miss",
            "offer": {"activity": "walking", "minutes": 10},
        },
        "fallback": {"activity": "walking", "minutes": 10},
        "is_paused": False,
        "this_week": [
            week_item(tuesday, "2026-12-29", "yoga", "unknown"),
            week_item(today, "2026-12-31", "walking", "planned"),
            week_item(saturday, "2027-01-02", "yoga", "planned"),
        ],
        "next_session": {"local_date": "2027-01-02", "activity": "yoga"},
        "can_plan_next_week": True,
    }


def test_a_reschedule_offer_is_sent_as_hh_mm(
    db: Session, client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    freeze(monkeypatch, NOON)
    # Plan B is no shorter than today's session, so it can't be offered.
    user_id = sign_in_completed(db, client, fallback_minutes=20)
    today = make_action(user_id, "2026-12-31")
    add(db, today)
    db.add(make_checkin(today, "not_now", NOON - timedelta(hours=1)))
    db.commit()

    assert get_today(client)["decision"] == {
        "action": "offer_reschedule",
        "reason_code": "not_now_try_later",
        "offer": {"earliest_start": "12:15"},
    }


@pytest.mark.parametrize(
    ("today", "last_planned", "can_plan"),
    [
        ("2026-12-31", "2027-01-03", True),  # the coming Sunday
        ("2026-12-31", "2027-01-04", False),  # the Monday after it
        ("2027-01-03", "2027-01-03", True),  # on a Sunday, "coming Sunday" is today
        ("2027-01-03", "2027-01-04", False),
    ],
)
def test_next_week_can_be_planned_when_nothing_follows_the_coming_sunday(
    db: Session,
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
    today: str,
    last_planned: str,
    can_plan: bool,
) -> None:
    freeze(monkeypatch, datetime.fromisoformat(f"{today}T17:00:00+00:00"))
    user_id = sign_in_completed(db, client)
    add(db, make_action(user_id, last_planned))

    assert get_today(client)["can_plan_next_week"] is can_plan


def test_the_highest_plan_version_is_the_effective_one(
    db: Session, client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    freeze(monkeypatch, NOON)
    user_id = sign_in_completed(db, client)
    old_past = make_action(user_id, "2026-12-30")
    new_past = make_action(user_id, "2026-12-30", plan_version=2, status="done")
    old_today = make_action(user_id, "2026-12-31")
    new_today = make_action(user_id, "2026-12-31", plan_version=2, activity="yoga")
    old_next = make_action(user_id, "2027-01-01")
    new_next = make_action(user_id, "2027-01-01", plan_version=2, activity="cycling")
    # A date that version 2 doesn't cover keeps its version 1 row.
    only_old = make_action(user_id, "2027-01-02")
    add(db, new_past, old_past, new_today, old_today, new_next, old_next, only_old)

    body = get_today(client)

    assert body["today"]["id"] == str(new_today.id)
    assert [item["id"] for item in body["this_week"]] == [
        str(row.id) for row in (new_past, new_today, new_next, only_old)
    ]
    assert body["next_session"] == {"local_date": "2027-01-01", "activity": "cycling"}
    # Version 2's `done` row is the previous one, so there is no restart offer.
    assert body["decision"]["reason_code"] == "planned_today"
    # A replaced row is left as it was.
    assert reload(db, old_past).status == "planned"


def test_only_past_planned_actions_become_unknown(
    db: Session, client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    freeze(monkeypatch, NOON)
    user_id = sign_in_completed(db, client)
    past = make_action(user_id, "2026-12-29")
    done = make_action(user_id, "2026-12-30", status="done")
    today = make_action(user_id, "2026-12-31")
    future = make_action(user_id, "2027-01-01")
    add(db, past, done, today, future)

    get_today(client)

    rows = [reload(db, row) for row in (past, done, today, future)]
    assert [row.status for row in rows] == ["unknown", "done", "planned", "planned"]
    assert past.updated_at == NOON

    freeze(monkeypatch, NOON + timedelta(minutes=1))
    get_today(client)

    assert reload(db, past).status == "unknown"
    assert past.updated_at == NOON


def test_a_decision_is_recorded_only_when_it_changes(
    db: Session, client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    freeze(monkeypatch, NOON)
    user_id = sign_in_completed(db, client)
    today = make_action(user_id, "2026-12-31")
    add(db, today)

    get_today(client)
    freeze(monkeypatch, NOON + timedelta(minutes=1))
    get_today(client)

    [first] = decisions(db)
    assert (first.trigger_type, first.planned_action_id, first.checkin_id) == (
        "today_view",
        today.id,
        None,
    )
    assert (first.action, first.reason_code) == ("remind_plan", "planned_today")
    assert (first.policy_version, first.created_at) == (POLICY_VERSION, NOON)

    db.add(make_pause(user_id))
    db.commit()
    freeze(monkeypatch, NOON + timedelta(minutes=2))
    get_today(client)
    freeze(monkeypatch, NOON + timedelta(minutes=3))
    get_today(client)

    assert [row.reason_code for row in decisions(db)] == ["planned_today", "paused"]


def test_a_decision_that_returns_to_an_earlier_one_is_recorded_again(
    db: Session, client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    freeze(monkeypatch, NOON)
    user_id = sign_in_completed(db, client)
    add(db, make_action(user_id, "2026-12-31"))
    get_today(client)
    pause = make_pause(user_id)
    db.add(pause)
    db.commit()
    freeze(monkeypatch, NOON + timedelta(minutes=1))
    get_today(client)
    pause.cleared_at = datetime.now(UTC) + timedelta(days=1)
    db.commit()
    freeze(monkeypatch, NOON + timedelta(minutes=2))
    get_today(client)

    assert [row.reason_code for row in decisions(db)] == [
        "planned_today",
        "paused",
        "planned_today",
    ]


def test_with_nothing_planned_there_is_one_decision_per_local_day(
    db: Session, client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    sign_in_completed(db, client)
    # 23:00 and 23:30 on the 30th in Toronto (both the 31st in UTC), then the 31st.
    for now in (
        datetime(2026, 12, 31, 4, tzinfo=UTC),
        datetime(2026, 12, 31, 4, 30, tzinfo=UTC),
        NOON,
    ):
        freeze(monkeypatch, now)
        body = get_today(client)

    assert body["today"] is None
    assert body["next_session"] is None
    assert body["this_week"] == []
    assert [(row.reason_code, row.planned_action_id) for row in decisions(db)] == [
        ("nothing_planned", None),
        ("nothing_planned", None),
    ]


def test_the_inputs_hash_matches_spec_003(
    db: Session, client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Seconds are dropped from the local time.
    freeze(monkeypatch, NOON + timedelta(seconds=45))
    user_id = sign_in_completed(db, client, fallback_activity="yoga", fallback_minutes=15)
    yesterday = make_action(user_id, "2026-12-30")
    today = make_action(user_id, "2026-12-31")
    add(db, yesterday, today)
    # The newest response wins, whatever the insert order.
    db.add(make_checkin(today, "later", NOON - timedelta(hours=1)))
    db.add(make_checkin(today, "not_now", NOON - timedelta(hours=2)))
    db.add(make_checkin(yesterday, "rest", NOON))
    db.commit()
    # Yesterday's check-in must not change its status here: only W4 does that.
    canonical = (
        '{"fallback_activity":"yoga","fallback_minutes":15,"last_response_today":"later",'
        '"local_date":"2026-12-31","local_time":"12:00","paused":false,'
        '"previous_status":"unknown","today":{"activity":"walking",'
        f'"id":"{today.id}","planned_minutes":20,"status":"planned",'
        '"window_end":"09:00","window_start":"07:00"}}'
    )

    get_today(client)

    [decision] = decisions(db)
    assert decision.inputs_hash == hashlib.sha256(canonical.encode()).hexdigest()


@pytest.mark.parametrize(
    ("timezone", "local_date", "yesterday_status"),
    [
        # 02:00 UTC on the 31st is still the 30th in Toronto.
        ("America/Toronto", "2026-12-30", "planned"),
        ("Pacific/Auckland", "2026-12-31", "unknown"),
    ],
)
def test_today_follows_the_users_time_zone(
    db: Session,
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
    timezone: str,
    local_date: str,
    yesterday_status: str,
) -> None:
    freeze(monkeypatch, datetime(2026, 12, 31, 2, tzinfo=UTC))
    user_id = sign_in_completed(db, client, timezone=timezone)
    wednesday = make_action(user_id, "2026-12-30")
    thursday = make_action(user_id, "2026-12-31")
    add(db, wednesday, thursday)

    body = get_today(client)

    assert body["local_date"] == local_date
    expected = wednesday if local_date == "2026-12-30" else thursday
    assert body["today"]["id"] == str(expected.id)
    assert reload(db, wednesday).status == yesterday_status


@pytest.mark.parametrize("has_own_action", [True, False])
def test_another_users_rows_are_never_read_or_changed(
    db: Session, client: TestClient, monkeypatch: pytest.MonkeyPatch, has_own_action: bool
) -> None:
    freeze(monkeypatch, NOON)
    other_id = sign_in_completed(db, client, fallback_activity="cycling")
    theirs = [
        make_action(other_id, day, plan_version=2, activity="cycling", status=status)
        for day, status in (
            ("2026-12-29", "planned"),
            ("2026-12-30", "unknown"),  # would trigger a restart offer
            ("2026-12-31", "planned"),
            ("2027-01-01", "planned"),
            ("2027-01-04", "planned"),
        )
    ]
    add(db, *theirs)
    db.add(make_pause(other_id))
    user_id = sign_in_completed(db, client)
    own = make_action(user_id, "2026-12-31") if has_own_action else None
    if own:
        add(db, own)
    reason = "planned_today" if own else "nothing_planned"
    # Stray rows that only the `user_id` filters keep out: the same decision as the one
    # about to be recorded, and a response to the user's own action.
    db.add(
        Decision(
            user_id=other_id,
            trigger_type="today_view",
            planned_action_id=own.id if own else None,
            action="remind_plan" if own else "no_action",
            reason_code=reason,
            policy_version=POLICY_VERSION,
            inputs_hash="0" * 64,
            created_at=NOON - timedelta(minutes=1),
        )
    )
    if own:
        stray = make_checkin(own, "not_now", NOON)
        stray.user_id = other_id
        db.add(stray)
    db.commit()

    body = get_today(client)

    assert (body["today"] or {}).get("id") == (str(own.id) if own else None)
    assert [item["id"] for item in body["this_week"]] == ([str(own.id)] if own else [])
    assert body["next_session"] is None
    assert body["can_plan_next_week"] is True
    assert body["is_paused"] is False
    assert body["fallback"]["activity"] == "walking"
    assert body["decision"]["reason_code"] == reason
    assert reload(db, theirs[0]).status == "planned"
    assert [row.user_id for row in decisions(db)] == [other_id, user_id]


def test_today_needs_a_signed_in_user(client: TestClient) -> None:
    assert client.get(TODAY_URL).status_code == 401


def test_today_needs_a_completed_onboarding(db: Session, client: TestClient) -> None:
    sign_in(db, client, onboarding_step="plan")

    response = client.get(TODAY_URL)

    assert response.status_code == 409
    assert response.json()["error"]["current_step"] == "plan"
    assert decisions(db) == []
