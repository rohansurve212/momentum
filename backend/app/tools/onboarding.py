"""Onboarding steps. Each write locks the user row and commits once."""

import uuid
from collections import Counter
from datetime import date, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session

from app.config import REPO_ROOT
from app.models import Pause, PlannedAction, Profile, User
from app.policy.plan_template import build_first_plan, first_plan_range
from app.schemas.onboarding import (
    ClearPauseRequest,
    ClearPauseResponse,
    ConsentRequest,
    ConsentText,
    ProfileInput,
    ProfileRequest,
    ReadinessRequest,
    ReadinessResponse,
    StepResponse,
    TimeWindow,
)
from app.schemas.plan import (
    ConfirmPlanRequest,
    ConfirmSession,
    CurrentPlan,
    FieldError,
    PlannedSession,
    PlanPreview,
    PlanRange,
)
from app.tools import auth
from app.tools.auth import is_user_paused

CONSENT_VERSION = "2026-12-v1"
CONSENT_PATH = REPO_ROOT / "docs" / "content" / f"consent-{CONSENT_VERSION}.md"
MAX_SESSIONS_PER_WEEK = 5


class WrongStep(Exception):
    def __init__(self, current_step: str) -> None:
        super().__init__(current_step)
        self.current_step = current_step


class NoActiveReadinessPause(Exception):
    pass


class ConsentVersionMismatch(Exception):
    pass


class PlanStale(Exception):
    """The date changed since the preview."""


class InvalidPlan(Exception):
    def __init__(self, errors: list[FieldError]) -> None:
        super().__init__(len(errors))
        self.errors = errors


def _user_query(user_id: uuid.UUID) -> Select[User]:
    # populate_existing: a copy already in the session would hide a step saved by another
    # request.
    return select(User).where(User.id == user_id).execution_options(populate_existing=True)


def _require_one_of(user: User, steps: tuple[str, ...]) -> User:
    if user.onboarding_step not in steps:
        raise WrongStep(user.onboarding_step)
    return user


def lock_user_at_step(db: Session, user_id: uuid.UUID, *steps: str) -> User:
    """Lock the user row until commit or rollback, and require one of `steps`."""
    return _require_one_of(db.scalars(_user_query(user_id).with_for_update()).one(), steps)


def require_step(db: Session, user_id: uuid.UUID, *steps: str) -> User:
    """Require one of `steps` without locking. For tools that write nothing."""
    return _require_one_of(db.scalars(_user_query(user_id)).one(), steps)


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


def preview_first_plan(db: Session, user_id: uuid.UUID) -> PlanPreview:
    """The template's plan from tomorrow. Saves nothing."""
    user = require_step(db, user_id, "plan")
    profile = _profile_input(db, user_id)
    today = _today_local(user)
    start, end = first_plan_range(today, profile.preferred_days)
    return PlanPreview(
        range=PlanRange(start=start, end=end),
        activities=profile.activities,
        sessions=build_first_plan(profile, today),
    )


def confirm_first_plan(db: Session, user_id: uuid.UUID, request: ConfirmPlanRequest) -> CurrentPlan:
    """Check the user's sessions against today's range, then save them as plan version 1."""
    user = lock_user_at_step(db, user_id, "plan")
    profile = _profile_input(db, user_id)
    start, end = first_plan_range(_today_local(user), profile.preferred_days)
    # Ahead of the other checks: a new preview replaces the whole list anyway.
    if any(item.local_date < start for item in request.sessions):
        raise PlanStale
    errors = _plan_errors(request.sessions, end, profile.activities)
    if errors:
        raise InvalidPlan(errors)
    db.add_all(
        PlannedAction(
            user_id=user_id,
            plan_version=1,
            local_date=item.local_date,
            window_start=item.window.start,
            window_end=item.window.end,
            activity=item.activity,
            planned_minutes=item.planned_minutes,
        )
        for item in request.sessions
    )
    user.onboarding_step = "complete"
    db.flush()
    plan = _latest_plan(db, user_id)
    db.commit()
    return plan


def get_current_plan(db: Session, user_id: uuid.UUID) -> CurrentPlan:
    require_step(db, user_id, "complete")
    return _latest_plan(db, user_id)


def _today_local(user: User) -> date:
    # Saved by the profile step, which comes before any plan.
    assert user.timezone is not None
    return auth.utc_now().astimezone(ZoneInfo(user.timezone)).date()


def _profile_input(db: Session, user_id: uuid.UUID) -> ProfileInput:
    profile = db.scalars(select(Profile).where(Profile.user_id == user_id)).one()
    return ProfileInput.model_validate(
        {
            "activities": profile.activities,
            "preferred_days": profile.preferred_days,
            "default_window": TimeWindow(
                start=profile.default_window_start, end=profile.default_window_end
            ),
            "day_windows": profile.day_windows,
            "realistic_minutes": profile.realistic_minutes,
        }
    )


def _plan_errors(
    sessions: list[ConfirmSession], end: date, activities: list[str]
) -> list[FieldError]:
    """Every rule the sessions break. No message repeats a submitted value."""
    errors: list[FieldError] = []

    def reject(index: int, field: str, msg: str) -> None:
        errors.append(FieldError(loc=["body", "sessions", index, field], msg=msg))

    seen: set[date] = set()
    for index, item in enumerate(sessions):
        if item.local_date > end:
            reject(index, "local_date", "Choose a date within the plan range")
        if item.local_date in seen:
            reject(index, "local_date", "Only one session per date")
        seen.add(item.local_date)
        if item.activity not in activities:
            reject(index, "activity", "Choose one of your activities")

    per_week: Counter[date] = Counter()
    for index, item in sorted(enumerate(sessions), key=lambda pair: pair[1].local_date):
        monday = item.local_date - timedelta(days=item.local_date.weekday())
        per_week[monday] += 1
        if per_week[monday] > MAX_SESSIONS_PER_WEEK:
            reject(index, "local_date", "At most 5 sessions in a week")
    return errors


def _latest_plan(db: Session, user_id: uuid.UUID) -> CurrentPlan:
    latest = select(func.max(PlannedAction.plan_version)).where(PlannedAction.user_id == user_id)
    rows = db.scalars(
        select(PlannedAction)
        .where(
            PlannedAction.user_id == user_id,
            PlannedAction.plan_version == latest.scalar_subquery(),
        )
        .order_by(PlannedAction.local_date)
    ).all()
    return CurrentPlan(
        plan_version=rows[0].plan_version,
        sessions=[
            PlannedSession(
                id=row.id,
                local_date=row.local_date,
                activity=row.activity,
                planned_minutes=row.planned_minutes,
                window=TimeWindow(start=row.window_start, end=row.window_end),
                status=row.status,
            )
            for row in rows
        ],
    )
