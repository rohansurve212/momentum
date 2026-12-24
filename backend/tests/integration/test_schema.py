"""Spec 001 schema tests for `users` and `sessions`."""

import uuid
from datetime import UTC, datetime, time, timedelta, timezone
from typing import Any

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.db import engine
from app.models import UserSession
from tests.integration.conftest import add_user, assert_rejected, make_user


def make_session(user_id: uuid.UUID, **overrides: Any) -> UserSession:
    values: dict[str, Any] = {
        "user_id": user_id,
        "token_hash": uuid.uuid4().hex * 2,
        "expires_at": datetime.now(UTC) + timedelta(days=30),
    }
    return UserSession(**(values | overrides))


def test_migration_round_trip(alembic_config: Config) -> None:
    command.upgrade(alembic_config, "head")
    try:
        command.downgrade(alembic_config, "base")
    finally:
        command.upgrade(alembic_config, "head")


def test_models_match_migrations(alembic_config: Config) -> None:
    command.check(alembic_config)


@pytest.mark.parametrize(
    ("overrides", "constraint"),
    [
        ({"onboarding_step": "done"}, "ck_users_onboarding_step"),
        ({"email": "Upper@example.com"}, "ck_users_email_lowercase"),
        ({"quiet_hours_start": time(22)}, "ck_users_quiet_hours_paired"),
        ({"quiet_hours_end": time(7)}, "ck_users_quiet_hours_paired"),
        ({"consent_version": "v1"}, "ck_users_consent_paired"),
        ({"consent_at": datetime(2026, 1, 1, tzinfo=UTC)}, "ck_users_consent_paired"),
    ],
)
def test_users_checks(db: Session, overrides: dict[str, Any], constraint: str) -> None:
    assert_rejected(db, make_user(**overrides), constraint)


@pytest.mark.parametrize(
    ("overrides", "constraint"),
    [
        ({"token_hash": "A" * 64}, "ck_sessions_token_hash_format"),
        ({"expires_at": datetime(2000, 1, 1, tzinfo=UTC)}, "ck_sessions_expires_after_created"),
    ],
)
def test_sessions_checks(db: Session, overrides: dict[str, Any], constraint: str) -> None:
    user = add_user(db)
    assert_rejected(db, make_session(user.id, **overrides), constraint)


def test_paired_columns_accept_both_set(db: Session) -> None:
    add_user(
        db,
        quiet_hours_start=time(22),
        quiet_hours_end=time(7),
        consent_version="v1",
        consent_at=datetime.now(UTC),
    )


@pytest.mark.parametrize("column", ["email", "google_sub"])
def test_users_unique(db: Session, column: str) -> None:
    first = add_user(db)
    duplicate = make_user(**{column: getattr(first, column)})
    assert_rejected(db, duplicate, f"uq_users_{column}")


def test_sessions_unique_token_hash(db: Session) -> None:
    user = add_user(db)
    first = make_session(user.id)
    db.add(first)
    db.flush()
    duplicate = make_session(user.id, token_hash=first.token_hash)
    assert_rejected(db, duplicate, "uq_sessions_token_hash")


def test_defaults(db: Session) -> None:
    user = add_user(db)
    session = make_session(user.id)
    db.add(session)
    db.flush()

    assert user.onboarding_step == "consent"
    assert user.created_at is not None
    assert user.updated_at is not None
    assert session.created_at is not None
    assert session.last_seen_at is not None


def test_timestamps_read_back_as_utc(db: Session) -> None:
    consent_at = datetime(2026, 3, 1, 9, 30, tzinfo=timezone(timedelta(hours=-5)))
    user = add_user(db, consent_version="v1", consent_at=consent_at)
    db.expire(user)

    assert user.consent_at == consent_at
    for value in (user.consent_at, user.created_at, user.updated_at):
        assert value is not None
        assert value.utcoffset() == timedelta(0)


def test_app_engine_connects_in_utc() -> None:
    with engine.connect() as connection:
        assert connection.scalar(text("SELECT current_setting('TimeZone')")) == "UTC"


def test_deleting_user_deletes_sessions(db: Session) -> None:
    user = add_user(db)
    db.add(make_session(user.id))
    db.flush()

    db.execute(text("DELETE FROM users WHERE id = :id"), {"id": user.id})

    count = db.scalar(text("SELECT count(*) FROM sessions WHERE user_id = :id"), {"id": user.id})
    assert count == 0
