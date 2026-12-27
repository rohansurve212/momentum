"""Onboarding steps. Each write locks the user row and commits once."""

import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import REPO_ROOT
from app.models import Pause, Profile, User
from app.schemas.onboarding import (
    ClearPauseRequest,
    ClearPauseResponse,
    ConsentRequest,
    ConsentText,
    ProfileRequest,
    ReadinessRequest,
    ReadinessResponse,
    StepResponse,
)
from app.tools.auth import is_user_paused

CONSENT_VERSION = "2026-12-v1"
CONSENT_PATH = REPO_ROOT / "docs" / "content" / f"consent-{CONSENT_VERSION}.md"


class WrongStep(Exception):
    def __init__(self, current_step: str) -> None:
        super().__init__(current_step)
        self.current_step = current_step


class NoActiveReadinessPause(Exception):
    pass


class ConsentVersionMismatch(Exception):
    pass


def lock_user_at_step(db: Session, user_id: uuid.UUID, *steps: str) -> User:
    """Lock the user row until commit or rollback, and require one of `steps`."""
    # populate_existing: a copy already in the session would hide a step saved by the
    # request we just waited for.
    user = db.scalars(
        select(User)
        .where(User.id == user_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    ).one()
    if user.onboarding_step not in steps:
        raise WrongStep(user.onboarding_step)
    return user


def get_consent_text() -> ConsentText:
    return ConsentText(
        version=CONSENT_VERSION, text_markdown=CONSENT_PATH.read_text(encoding="utf-8")
    )


def record_consent(db: Session, user_id: uuid.UUID, request: ConsentRequest) -> StepResponse:
    user = lock_user_at_step(db, user_id, "consent")
    if request.consent_version != CONSENT_VERSION:
        raise ConsentVersionMismatch
    user.consent_version = CONSENT_VERSION
    user.consent_at = func.now()
    user.onboarding_step = "readiness"
    db.commit()
    return StepResponse(onboarding_step="readiness")


def submit_readiness(
    db: Session, user_id: uuid.UUID, request: ReadinessRequest
) -> ReadinessResponse:
    user = lock_user_at_step(db, user_id, "readiness")
    paused = is_user_paused(db, user_id)
    # At most one active pause: an existing one stands.
    if any(request.answers) and not paused:
        db.add(Pause(user_id=user_id, reason="readiness"))
        paused = True
    user.onboarding_step = "profile"
    db.commit()
    return ReadinessResponse(paused=paused, onboarding_step="profile")


def save_profile(db: Session, user_id: uuid.UUID, request: ProfileRequest) -> StepResponse:
    user = lock_user_at_step(db, user_id, "profile")
    db.add(
        Profile(
            user_id=user_id,
            goal=request.goal,
            activities=request.activities,
            preferred_days=request.preferred_days,
            default_window_start=request.default_window.start,
            default_window_end=request.default_window.end,
            day_windows={
                day: window.model_dump(mode="json") for day, window in request.day_windows.items()
            },
            realistic_minutes=request.realistic_minutes,
            fallback_activity=request.fallback.activity,
            fallback_minutes=request.fallback.minutes,
        )
    )
    user.timezone = request.timezone
    user.quiet_hours_start = request.quiet_hours.start
    user.quiet_hours_end = request.quiet_hours.end
    user.onboarding_step = "plan"
    db.commit()
    return StepResponse(onboarding_step="plan")


def clear_readiness_pause(
    db: Session, user_id: uuid.UUID, request: ClearPauseRequest
) -> ClearPauseResponse:
    """Clear the readiness pause only. `request` proves the user confirmed."""
    lock_user_at_step(db, user_id, "profile", "plan", "complete")
    pause = db.scalar(
        select(Pause).where(
            Pause.user_id == user_id, Pause.reason == "readiness", Pause.cleared_at.is_(None)
        )
    )
    if pause is None:
        raise NoActiveReadinessPause
    # The database clock, which also set `started_at`.
    pause.cleared_at = func.now()
    db.flush()
    paused = is_user_paused(db, user_id)
    db.commit()
    return ClearPauseResponse(paused=paused)
