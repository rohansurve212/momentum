"""The today view (spec 004). Each write locks the user row and commits once.

The effective planned action for a date is the row with the highest `plan_version`.
"""

import uuid
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import exists, select, update
from sqlalchemy.dialects.postgresql import distinct_on
from sqlalchemy.orm import Session

from app.models import Checkin, Decision, PlannedAction, Profile
from app.policy.decide import decide, inputs_hash
from app.schemas.onboarding import TimeWindow
from app.schemas.policy import ActivityOffer, PolicyDecision, PolicyInputs, TodayAction
from app.schemas.today import NextSession, PlannedToday, TodayDecision, TodayView, WeekItem
from app.tools import auth
from app.tools.auth import is_user_paused
from app.tools.onboarding import lock_user_at_step


def get_today(db: Session, user_id: uuid.UUID) -> TodayView:
    """Mark past days unknown, ask the policy, and record the decision if it changed."""
    user = lock_user_at_step(db, user_id, "complete")
    # Saved by the profile step, which comes before `complete`.
    assert user.timezone is not None
    zone = ZoneInfo(user.timezone)
    # Read after the lock, so that rows written by concurrent requests are in order.
    now = auth.utc_now()
    local_now = now.astimezone(zone)

    _mark_past_unknown(db, user_id, local_now.date(), now)
    inputs = _policy_inputs(db, user_id, local_now)
    decision = decide(inputs)
    _record_if_changed(db, user_id, inputs, decision, now, zone)
    view = _today_view(db, user_id, inputs, decision)
    db.commit()
    return view


def _mark_past_unknown(db: Session, user_id: uuid.UUID, today: date, now: datetime) -> None:
    # Pick the effective rows first, then filter on status. Filtering inside the subquery
    # would pick up a replaced version of a date whose newer row is no longer `planned`.
    effective_past = (
        select(PlannedAction.id)
        .where(PlannedAction.user_id == user_id, PlannedAction.local_date < today)
        .ext(distinct_on(PlannedAction.local_date))
        .order_by(PlannedAction.local_date, PlannedAction.plan_version.desc())
    )
    db.execute(
        update(PlannedAction)
        .where(PlannedAction.id.in_(effective_past), PlannedAction.status == "planned")
        .values(status="unknown", updated_at=now)
    )


def _effective_actions(
    db: Session, user_id: uuid.UUID, start: date, end: date
) -> list[PlannedAction]:
    query = (
        select(PlannedAction)
        .where(PlannedAction.user_id == user_id, PlannedAction.local_date.between(start, end))
        .ext(distinct_on(PlannedAction.local_date))
        .order_by(PlannedAction.local_date, PlannedAction.plan_version.desc())
    )
    return list(db.scalars(query))


def _policy_inputs(db: Session, user_id: uuid.UUID, local_now: datetime) -> PolicyInputs:
    today = local_now.date()
    profile = db.scalars(select(Profile).where(Profile.user_id == user_id)).one()
    rows = _effective_actions(db, user_id, today, today)
    action = (
        # `model_validate`: the column is a plain `str`, checked here against the literals.
        TodayAction.model_validate(
            {
                "id": rows[0].id,
                "activity": rows[0].activity,
                "planned_minutes": rows[0].planned_minutes,
                "window_start": rows[0].window_start,
                "window_end": rows[0].window_end,
                "status": rows[0].status,
            }
        )
        if rows
        else None
    )
    return PolicyInputs.model_validate(
        {
            "local_date": today,
            "local_time": local_now.time().replace(second=0, microsecond=0),
            "paused": is_user_paused(db, user_id),
            "today": action,
            "last_response_today": _last_response(db, user_id, action.id) if action else None,
            "previous_status": _previous_status(db, user_id, today),
            "fallback_activity": profile.fallback_activity,
            "fallback_minutes": profile.fallback_minutes,
        }
    )


def _last_response(db: Session, user_id: uuid.UUID, action_id: uuid.UUID) -> str | None:
    return db.scalar(
        select(Checkin.response)
        .where(
            Checkin.user_id == user_id,
            Checkin.planned_action_id == action_id,
            Checkin.response.is_not(None),
        )
        .order_by(Checkin.created_at.desc())
        .limit(1)
    )


def _previous_status(db: Session, user_id: uuid.UUID, today: date) -> str | None:
    return db.scalar(
        select(PlannedAction.status)
        .where(PlannedAction.user_id == user_id, PlannedAction.local_date < today)
        .order_by(PlannedAction.local_date.desc(), PlannedAction.plan_version.desc())
        .limit(1)
    )


def _record_if_changed(
    db: Session,
    user_id: uuid.UUID,
    inputs: PolicyInputs,
    decision: PolicyDecision,
    now: datetime,
    zone: ZoneInfo,
) -> None:
    """Add a `today_view` decision unless the latest one already says the same."""
    action_id = inputs.today.id if inputs.today else None
    query = select(Decision).where(Decision.user_id == user_id)
    if action_id is not None:
        query = query.where(Decision.planned_action_id == action_id)
    latest = db.scalar(query.order_by(Decision.created_at.desc()).limit(1))
    # With nothing planned today, only a decision made today counts.
    if latest and action_id is None:
        if latest.created_at.astimezone(zone).date() != inputs.local_date:
            latest = None

    if latest and (latest.action, latest.reason_code, latest.policy_version) == (
        decision.action,
        decision.reason_code,
        decision.policy_version,
    ):
        return
    db.add(
        Decision(
            user_id=user_id,
            trigger_type="today_view",
            planned_action_id=action_id,
            action=decision.action,
            reason_code=decision.reason_code,
            policy_version=decision.policy_version,
            inputs_hash=inputs_hash(inputs),
            created_at=now,
        )
    )


def _today_view(
    db: Session, user_id: uuid.UUID, inputs: PolicyInputs, decision: PolicyDecision
) -> TodayView:
    today = inputs.local_date
    monday = today - timedelta(days=today.weekday())
    sunday = monday + timedelta(days=6)
    upcoming = db.scalar(
        select(PlannedAction)
        .where(PlannedAction.user_id == user_id, PlannedAction.local_date > today)
        .order_by(PlannedAction.local_date, PlannedAction.plan_version.desc())
        .limit(1)
    )
    later_weeks = exists().where(
        PlannedAction.user_id == user_id, PlannedAction.local_date > sunday
    )
    action = inputs.today
    return TodayView(
        local_date=today,
        today=PlannedToday(
            id=action.id,
            activity=action.activity,
            planned_minutes=action.planned_minutes,
            window=TimeWindow(start=action.window_start, end=action.window_end),
            status=action.status,
        )
        if action
        else None,
        decision=TodayDecision(
            action=decision.action, reason_code=decision.reason_code, offer=decision.offer
        ),
        fallback=ActivityOffer(activity=inputs.fallback_activity, minutes=inputs.fallback_minutes),
        is_paused=inputs.paused,
        this_week=[
            WeekItem(
                id=row.id,
                local_date=row.local_date,
                activity=row.activity,
                planned_minutes=row.planned_minutes,
                status=row.status,
            )
            for row in _effective_actions(db, user_id, monday, sunday)
        ],
        next_session=NextSession(local_date=upcoming.local_date, activity=upcoming.activity)
        if upcoming
        else None,
        can_plan_next_week=not db.scalar(select(later_weeks)),
    )
