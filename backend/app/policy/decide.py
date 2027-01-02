"""The decision policy (spec 003). Pure: no I/O and no clock reads."""

import hashlib
import json
from datetime import time

from app.schemas.policy import (
    ActivityOffer,
    Offer,
    PolicyAction,
    PolicyDecision,
    PolicyInputs,
    ReasonCode,
    RescheduleOffer,
)

# Every change to a rule, an input or a reason code bumps this.
POLICY_VERSION = "0.1.0"

# The latest time that is still at least 30 minutes before midnight.
_LATEST_RESCHEDULE = time(23, 30)


def decide(inputs: PolicyInputs) -> PolicyDecision:
    """What the today view should offer. First matching rule wins."""
    today = inputs.today
    if inputs.paused:
        return _decision("pause", "paused")
    if today is None:
        return _decision("no_action", "nothing_planned")
    if today.status in ("done", "shortened"):
        return _decision("no_action", "done_today")
    if today.status == "rest":
        return _decision("no_action", "rest_today")

    if inputs.last_response_today == "not_now":
        if inputs.fallback_minutes < today.planned_minutes:
            plan_b = ActivityOffer(
                activity=inputs.fallback_activity, minutes=inputs.fallback_minutes
            )
            return _decision("offer_shorter", "not_now_try_plan_b", plan_b)
        if inputs.local_time <= _LATEST_RESCHEDULE:
            later = RescheduleOffer(earliest_start=_next_quarter_hour(inputs.local_time))
            return _decision("offer_reschedule", "not_now_try_later", later)
        return _decision("no_action", "not_now_end_of_day")

    missed = inputs.previous_status in ("unknown", "skipped")
    if missed and inputs.last_response_today is None:
        first_step = ActivityOffer(
            activity=today.activity,
            minutes=min(today.planned_minutes, inputs.fallback_minutes),
        )
        return _decision("offer_restart", "restart_after_miss", first_step)
    return _decision("remind_plan", "planned_today")


def inputs_hash(inputs: PolicyInputs) -> str:
    """Lowercase hex SHA-256 of the inputs as canonical JSON."""
    canonical = json.dumps(
        inputs.model_dump(mode="json"),
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _decision(
    action: PolicyAction, reason_code: ReasonCode, offer: Offer | None = None
) -> PolicyDecision:
    return PolicyDecision(
        action=action, reason_code=reason_code, offer=offer, policy_version=POLICY_VERSION
    )


def _next_quarter_hour(value: time) -> time:
    """The first quarter hour strictly after `value`, which must be before 23:45."""
    quarters = (value.hour * 60 + value.minute) // 15 + 1
    return time(*divmod(quarters * 15, 60))
