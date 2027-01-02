"""Row builders and assertions shared by the integration tests."""

import uuid
from datetime import UTC, date, datetime, time, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import Base, Checkin, Pause, PlannedAction, Profile, User, UserSession
from app.tools.auth import create_session

COOKIE = "momentum_session"
CSRF = {"X-Requested-With": "momentum"}


def freeze(monkeypatch: pytest.MonkeyPatch, now: datetime) -> None:
    monkeypatch.setattr("app.tools.auth.utc_now", lambda: now)


def sign_in(db: Session, client: TestClient, **user_fields: Any) -> str:
    """Add a user with a session, commit both, and put the cookie on `client`."""
    token = create_session(db, add_user(db, **user_fields).id)
    db.commit()
    client.cookies.set(COOKIE, token)
    return token


def make_user(**overrides: Any) -> User:
    unique = uuid.uuid4().hex
    values: dict[str, Any] = {"google_sub": unique, "email": f"{unique}@example.com"}
    return User(**(values | overrides))


def add_user(db: Session, **overrides: Any) -> User:
    user = make_user(**overrides)
    db.add(user)
    db.flush()
    return user


def assert_rejected(db: Session, row: Base, constraint: str) -> None:
    db.add(row)
    with pytest.raises(IntegrityError) as error:
        db.flush()
    assert error.value.orig.diag.constraint_name == constraint  # type: ignore[union-attr]


def make_session(user_id: uuid.UUID, **overrides: Any) -> UserSession:
    values: dict[str, Any] = {
        "user_id": user_id,
        "token_hash": uuid.uuid4().hex * 2,
        "expires_at": datetime.now(UTC) + timedelta(days=30),
    }
    return UserSession(**(values | overrides))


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


def profile_body(**overrides: Any) -> dict[str, Any]:
    """A valid `PUT /api/onboarding/profile` body."""
    values: dict[str, Any] = {
        "goal": "energy",
        "activities": ["walking", "yoga", "Pickleball"],
        "preferred_days": [0, 2, 4],
        "default_window": {"start": "07:00", "end": "09:00"},
        "day_windows": {"5": {"start": "09:00", "end": "11:00"}},
        "realistic_minutes": 20,
        "fallback": {"activity": "walking", "minutes": 10},
        "timezone": "America/Toronto",
        "quiet_hours": {"start": "21:00", "end": "07:00"},
    }
    return values | overrides


def make_pause(user_id: uuid.UUID, **overrides: Any) -> Pause:
    values: dict[str, Any] = {"user_id": user_id, "reason": "travel"}
    return Pause(**(values | overrides))


def plan_session(local_date: str, **overrides: Any) -> dict[str, Any]:
    """One session of a `POST /api/onboarding/plan/confirm` body."""
    values: dict[str, Any] = {
        "local_date": local_date,
        "activity": "walking",
        "planned_minutes": 20,
        "window": {"start": "07:00", "end": "08:00"},
    }
    return values | overrides


def sign_in_completed(
    db: Session, client: TestClient, timezone: str = "America/Toronto", **profile: Any
) -> uuid.UUID:
    """A signed-in user who has finished onboarding, with a profile. Returns their id."""
    user = add_user(db, onboarding_step="complete", timezone=timezone)
    db.add(make_profile(user.id, **profile))
    client.cookies.set(COOKIE, create_session(db, user.id))
    db.commit()
    return user.id


def make_action(user_id: uuid.UUID, local_date: str, **overrides: Any) -> PlannedAction:
    values: dict[str, Any] = {
        "user_id": user_id,
        "plan_version": 1,
        "local_date": date.fromisoformat(local_date),
        "window_start": time(7),
        "window_end": time(9),
        "activity": "walking",
        "planned_minutes": 20,
        "status": "planned",
    }
    return PlannedAction(**(values | overrides))


def make_checkin(action: PlannedAction, response: str, created_at: datetime) -> Checkin:
    return Checkin(
        user_id=action.user_id,
        planned_action_id=action.id,
        source="button",
        response=response,
        created_at=created_at,
    )
