"""Sessions. Only the SHA-256 of a token is ever stored."""

import hashlib
import secrets
import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import delete, exists, select, update
from sqlalchemy.orm import Session

from app.models import Pause, User, UserSession
from app.schemas.auth import SessionLookup, SessionUser

SESSION_LIFETIME = timedelta(days=30)
REFRESH_AFTER = timedelta(days=1)


def utc_now() -> datetime:
    return datetime.now(UTC)


def _hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def create_session(db: Session, user_id: uuid.UUID) -> str:
    token = secrets.token_urlsafe(32)
    now = utc_now()
    db.add(
        UserSession(
            user_id=user_id,
            token_hash=_hash_token(token),
            created_at=now,
            last_seen_at=now,
            expires_at=now + SESSION_LIFETIME,
        )
    )
    db.commit()
    return token


def get_user_for_session(db: Session, token: str) -> SessionLookup | None:
    """Return the session's user, rolling the expiry forward at most once a day."""
    row = db.execute(
        select(UserSession.id, UserSession.expires_at, UserSession.last_seen_at, User)
        .join(User, User.id == UserSession.user_id)
        .where(UserSession.token_hash == _hash_token(token))
    ).one_or_none()
    if row is None:
        return None

    session_id, expires_at, last_seen_at, user = row
    now = utc_now()
    if expires_at <= now:
        db.execute(delete(UserSession).where(UserSession.id == session_id))
        db.commit()
        return None

    lookup = SessionLookup(
        user=SessionUser.model_validate(user), refreshed=now - last_seen_at > REFRESH_AFTER
    )
    if lookup.refreshed:
        # A Core UPDATE, so a concurrent logout leaves nothing to update instead of failing.
        db.execute(
            update(UserSession)
            .where(UserSession.id == session_id)
            .values(last_seen_at=now, expires_at=now + SESSION_LIFETIME)
        )
        db.commit()
    return lookup


def delete_session(db: Session, token: str) -> None:
    db.execute(delete(UserSession).where(UserSession.token_hash == _hash_token(token)))
    db.commit()


def is_user_paused(db: Session, user_id: uuid.UUID) -> bool:
    active = exists().where(Pause.user_id == user_id, Pause.cleared_at.is_(None))
    return bool(db.scalar(select(active)))
