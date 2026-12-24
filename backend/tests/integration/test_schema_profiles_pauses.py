"""Spec 001 schema tests for `profiles` and `pauses`."""

import uuid
from datetime import UTC, datetime, time, timedelta
from typing import Any

import pytest
from sqlalchemy import JSON, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import Pause, Profile
from tests.integration.conftest import add_user, assert_rejected


def make_profile(user_id: uuid.UUID, **overrides: Any) -> Profile:
    """A minimal profile: only the columns without a default."""
    values: dict[str, Any] = {
        "user_id": user_id,
        "activities": ["walking"],
        "preferred_days": [0, 2, 4],
        "default_window_start": time(7),
        "default_window_end": time(8),
        "realistic_minutes": 20,
        "fallback_activity": "walking",
    }
    return Profile(**(values | overrides))


def make_pause(user_id: uuid.UUID, **overrides: Any) -> Pause:
    values: dict[str, Any] = {"user_id": user_id, "reason": "travel"}
    return Pause(**(values | overrides))


@pytest.mark.parametrize(
    ("overrides", "constraint"),
    [
        ({"goal": "strength"}, "goal"),
        ({"activities": []}, "activities_array"),
        ({"activities": ["walking"] * 9}, "activities_array"),
        ({"activities": {}}, "activities_array"),
        ({"activities": "walking"}, "activities_array"),
        ({"activities": JSON.NULL}, "activities_array"),
        ({"preferred_days": []}, "preferred_days_array"),
        ({"preferred_days": list(range(8))}, "preferred_days_array"),
        ({"preferred_days": {}}, "preferred_days_array"),
        ({"preferred_days": "monday"}, "preferred_days_array"),
        ({"preferred_days": JSON.NULL}, "preferred_days_array"),
        ({"default_window_end": time(7)}, "default_window_order"),
        ({"day_windows": []}, "day_windows_object"),
        ({"realistic_minutes": 25}, "realistic_minutes"),
        ({"fallback_minutes": 4}, "fallback_minutes"),
        ({"fallback_minutes": 31}, "fallback_minutes"),
        ({"weekly_change_rule": "none"}, "weekly_change_rule"),
    ],
)
def test_profiles_checks(db: Session, overrides: dict[str, Any], constraint: str) -> None:
    user = add_user(db)
    assert_rejected(db, make_profile(user.id, **overrides), f"ck_profiles_{constraint}")


@pytest.mark.parametrize("column", ["activities", "preferred_days"])
def test_profiles_python_none_is_sql_null(db: Session, column: str) -> None:
    user = add_user(db)
    db.add(make_profile(user.id, **{column: None}))
    with pytest.raises(IntegrityError) as error:
        db.flush()
    assert error.value.orig.diag.column_name == column  # type: ignore[union-attr]


def test_profiles_accept_longest_arrays(db: Session) -> None:
    user = add_user(db)
    db.add(make_profile(user.id, activities=["walking"] * 8, preferred_days=list(range(7))))
    db.flush()


def test_profiles_defaults(db: Session) -> None:
    profile = make_profile(add_user(db).id)
    db.add(profile)
    db.flush()

    assert profile.day_windows == {}
    assert profile.fallback_minutes == 10
    assert profile.weekly_change_rule == "no_increase_below_60pct"
    assert profile.created_at is not None
    assert profile.updated_at is not None


@pytest.mark.parametrize(
    ("overrides", "constraint"),
    [
        ({"reason": "holiday"}, "reason"),
        ({"cleared_at": datetime(2000, 1, 1, tzinfo=UTC)}, "cleared_after_started"),
    ],
)
def test_pauses_checks(db: Session, overrides: dict[str, Any], constraint: str) -> None:
    user = add_user(db)
    assert_rejected(db, make_pause(user.id, **overrides), f"ck_pauses_{constraint}")


def test_pauses_defaults(db: Session) -> None:
    pause = make_pause(add_user(db).id)
    db.add(pause)
    db.flush()

    assert pause.started_at is not None
    assert pause.cleared_at is None
    assert pause.created_at is not None
    assert pause.updated_at is not None


def test_second_active_pause_is_rejected(db: Session) -> None:
    user = add_user(db)
    db.add(make_pause(user.id))
    db.flush()
    assert_rejected(db, make_pause(user.id, reason="readiness"), "uq_pauses_user_id_active")


def test_cleared_pauses_do_not_block_new_ones(db: Session) -> None:
    user = add_user(db)
    later = datetime.now(UTC) + timedelta(days=1)
    db.add_all([make_pause(user.id, cleared_at=later), make_pause(user.id, cleared_at=later)])
    db.add(make_pause(user.id))
    db.flush()


def test_deleting_user_deletes_profile_and_pauses(db: Session) -> None:
    user = add_user(db)
    db.add_all([make_profile(user.id), make_pause(user.id)])
    db.flush()

    db.execute(text("DELETE FROM users WHERE id = :id"), {"id": user.id})

    for query in (
        "SELECT count(*) FROM profiles WHERE user_id = :id",
        "SELECT count(*) FROM pauses WHERE user_id = :id",
    ):
        assert db.scalar(text(query), {"id": user.id}) == 0
