"""Spec 001 schema tests for `planned_actions`, `checkins` and `decisions`."""

import uuid
from datetime import date, time
from typing import Any

import pytest
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.models import Checkin, Decision, PlannedAction
from tests.integration.factories import (
    add_user,
    assert_rejected,
    make_pause,
    make_profile,
    make_session,
)


def make_planned_action(user_id: uuid.UUID, **overrides: Any) -> PlannedAction:
    values: dict[str, Any] = {
        "user_id": user_id,
        "plan_version": 1,
        "local_date": date(2026, 3, 2),
        "window_start": time(7),
        "window_end": time(8),
        "activity": "walking",
        "planned_minutes": 20,
    }
    return PlannedAction(**(values | overrides))


def make_checkin(user_id: uuid.UUID, **overrides: Any) -> Checkin:
    """A minimal check-in: no response is a valid row."""
    values: dict[str, Any] = {"user_id": user_id, "source": "button"}
    return Checkin(**(values | overrides))


def make_decision(user_id: uuid.UUID, **overrides: Any) -> Decision:
    values: dict[str, Any] = {
        "user_id": user_id,
        "trigger_type": "checkin",
        "action": "no_action",
        "reason_code": "test_reason",
        "policy_version": "test",
        "inputs_hash": "test",
    }
    return Decision(**(values | overrides))


def add_linked_rows(db: Session, user_id: uuid.UUID) -> tuple[PlannedAction, Checkin, Decision]:
    """A planned action, a check-in on it, and a decision pointing at both."""
    action = make_planned_action(user_id)
    db.add(action)
    db.flush()
    checkin = make_checkin(user_id, planned_action_id=action.id)
    db.add(checkin)
    db.flush()
    decision = make_decision(user_id, planned_action_id=action.id, checkin_id=checkin.id)
    db.add(decision)
    db.flush()
    return action, checkin, decision


@pytest.mark.parametrize(
    ("overrides", "constraint"),
    [
        ({"plan_version": 0}, "plan_version_positive"),
        ({"window_end": time(7)}, "window_order"),
        ({"planned_minutes": 4}, "planned_minutes"),
        ({"planned_minutes": 181}, "planned_minutes"),
        ({"status": "missed"}, "status"),
    ],
)
def test_planned_actions_checks(db: Session, overrides: dict[str, Any], constraint: str) -> None:
    row = make_planned_action(add_user(db).id, **overrides)
    assert_rejected(db, row, f"ck_planned_actions_{constraint}")


@pytest.mark.parametrize(
    ("overrides", "constraint"),
    [
        ({"source": "sms"}, "source"),
        ({"response": "skipped"}, "response"),
        ({"actual_minutes": -1}, "actual_minutes"),
        ({"actual_minutes": 301}, "actual_minutes"),
    ],
)
def test_checkins_checks(db: Session, overrides: dict[str, Any], constraint: str) -> None:
    row = make_checkin(add_user(db).id, **overrides)
    assert_rejected(db, row, f"ck_checkins_{constraint}")


@pytest.mark.parametrize(
    ("overrides", "constraint"),
    [
        ({"trigger_type": "manual"}, "trigger_type"),
        ({"action": "nag"}, "action"),
    ],
)
def test_decisions_checks(db: Session, overrides: dict[str, Any], constraint: str) -> None:
    row = make_decision(add_user(db).id, **overrides)
    assert_rejected(db, row, f"ck_decisions_{constraint}")


@pytest.mark.parametrize("trigger_type", ["checkin", "scheduled_point", "today_view"])
def test_decision_trigger_types_are_accepted(db: Session, trigger_type: str) -> None:
    db.add(make_decision(add_user(db).id, trigger_type=trigger_type))
    db.flush()


def test_planned_action_is_unique_per_version_and_date(db: Session) -> None:
    user = add_user(db)
    db.add(make_planned_action(user.id))
    db.add(make_planned_action(user.id, plan_version=2))
    db.flush()
    assert_rejected(
        db,
        make_planned_action(user.id),
        "uq_planned_actions_user_id_plan_version_local_date",
    )


def test_defaults(db: Session) -> None:
    action, checkin, decision = add_linked_rows(db, add_user(db).id)

    assert action.status == "planned"
    assert action.updated_at is not None
    for row in (action, checkin, decision):
        assert row.created_at is not None
    # Unknown stays unknown: nothing fills in a missing response.
    assert checkin.response is None
    assert checkin.actual_minutes is None


def test_deleting_user_deletes_rows_from_all_tables(db: Session) -> None:
    user = add_user(db)
    db.add_all([make_session(user.id), make_profile(user.id), make_pause(user.id)])
    add_linked_rows(db, user.id)
    queries = [
        f"SELECT count(*) FROM {table} WHERE user_id = :id"
        for table in (
            "sessions",
            "profiles",
            "pauses",
            "planned_actions",
            "checkins",
            "decisions",
        )
    ]
    for query in queries:
        assert db.scalar(text(query), {"id": user.id}) == 1, query

    db.execute(text("DELETE FROM users WHERE id = :id"), {"id": user.id})

    for query in queries:
        assert db.scalar(text(query), {"id": user.id}) == 0, query


def test_deleting_planned_action_sets_references_to_null(db: Session) -> None:
    action, checkin, decision = add_linked_rows(db, add_user(db).id)

    db.execute(text("DELETE FROM planned_actions WHERE id = :id"), {"id": action.id})
    db.expire_all()

    assert checkin.planned_action_id is None
    assert decision.planned_action_id is None
    assert decision.checkin_id == checkin.id


def test_deleting_checkin_sets_decision_reference_to_null(db: Session) -> None:
    action, checkin, decision = add_linked_rows(db, add_user(db).id)
    action_id = action.id

    db.execute(text("DELETE FROM checkins WHERE id = :id"), {"id": checkin.id})
    db.expire(decision)

    assert decision.checkin_id is None
    assert decision.planned_action_id == action_id
