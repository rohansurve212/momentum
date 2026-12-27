"""Sign-in and sessions. Only the SHA-256 of a session token is ever stored."""

import hashlib
import secrets
import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import delete, exists, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import settings
from app.models import Pause, User, UserSession
from app.schemas.auth import GoogleIdentity, SessionLookup, SessionUser, SignInResult

SESSION_LIFETIME = timedelta(days=30)
REFRESH_AFTER = timedelta(days=1)


class EmailNotVerified(Exception):
    pass


class AccountConflict(Exception):
    """The email already belongs to a user with a different `google_sub`."""


def parse_allowed_emails(raw: str) -> frozenset[str]:
    return frozenset(email.strip().lower() for email in raw.split(",") if email.strip())


_ALLOWED_EMAILS = parse_allowed_emails(settings.allowed_emails)


def is_email_allowed(email: str) -> bool:
    return email.lower() in _ALLOWED_EMAILS


def get_or_create_user_from_google(
    db: Session, sub: str, email: str, email_verified: bool, display_name: str | None
) -> SessionUser:
    """Find the user by `sub` or add one. A helper: the caller commits."""
    if not email_verified:
        raise EmailNotVerified
    email = email.lower()
    retried = False
    while True:
        user = db.scalar(select(User).where(User.google_sub == sub))
        email_owner = db.scalar(select(User.id).where(User.email == email))
        if email_owner is not None and (user is None or user.id != email_owner):
            raise AccountConflict
        try:
            with db.begin_nested():
                if user is None:
                    user = User(google_sub=sub, email=email, display_name=display_name)
                    db.add(user)
                else:
                    user.email = email
                    user.display_name = display_name or user.display_name
            return SessionUser.model_validate(user)
        except IntegrityError:
            # A concurrent sign-in saved the same `sub` or email first: look again, once.
            if retried:
                raise
            retried = True


def complete_google_sign_in(db: Session, identity: GoogleIdentity) -> SignInResult:
    """Check the identity, then save the user and a new session in one transaction."""
    if not identity.email_verified:
        return SignInResult(failure="email_not_verified")
    if not is_email_allowed(identity.email):
        return SignInResult(failure="not_invited")
    try:
        user = get_or_create_user_from_google(
            db, identity.sub, identity.email, identity.email_verified, identity.display_name
        )
    except AccountConflict:
        return SignInResult(failure="account_conflict")
    token = create_session(db, user.id)
    db.commit()
    return SignInResult(token=token)


def utc_now() -> datetime:
    return datetime.now(UTC)


def _hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def create_session(db: Session, user_id: uuid.UUID) -> str:
    """A helper: the caller commits."""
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
    db.flush()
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
