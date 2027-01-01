"""Validation of the policy's input and output types (spec 003)."""

from datetime import UTC, time
from typing import get_args

import pytest
from pydantic import ValidationError

from app.schemas.policy import (
    ActivityOffer,
    PolicyAction,
    PolicyDecision,
    RescheduleOffer,
)
from tests.unit.factories import make_policy_inputs, make_today_action

ACTIVITY_OFFER = ActivityOffer(activity="walking", minutes=10)
RESCHEDULE_OFFER = RescheduleOffer(earliest_start=time(12, 15))
REQUIRED_OFFER = {
    "offer_shorter": ACTIVITY_OFFER,
    "offer_restart": ACTIVITY_OFFER,
    "offer_reschedule": RESCHEDULE_OFFER,
}


def make_decision_values(action: str, offer: object) -> dict[str, object]:
    return {
        "action": action,
        "reason_code": "planned_today",
        "offer": offer,
        "policy_version": "0.1.0",
    }


@pytest.mark.parametrize("action", get_args(PolicyAction))
@pytest.mark.parametrize(
    "offer", [None, ACTIVITY_OFFER, RESCHEDULE_OFFER], ids=["none", "activity", "reschedule"]
)
def test_offer_must_match_action(action: str, offer: object) -> None:
    values = make_decision_values(action, offer)
    if offer == REQUIRED_OFFER.get(action):
        assert PolicyDecision.model_validate(values).offer == offer
    else:
        with pytest.raises(ValidationError, match="does not match the action"):
            PolicyDecision.model_validate(values)


@pytest.mark.parametrize("field", ["action", "reason_code"])
def test_unknown_codes_are_rejected(field: str) -> None:
    values = make_decision_values("remind_plan", None) | {field: "nag"}
    with pytest.raises(ValidationError):
        PolicyDecision.model_validate(values)


def test_offer_shapes_do_not_mix() -> None:
    with pytest.raises(ValidationError):
        ActivityOffer.model_validate(
            {"activity": "walking", "minutes": 10, "earliest_start": time(12)}
        )


@pytest.mark.parametrize("value", [time(12, 0, 1), time(12, 0, 0, 1), time(12, tzinfo=UTC)])
def test_times_must_be_naive_whole_minutes(value: time) -> None:
    with pytest.raises(ValidationError):
        make_policy_inputs(local_time=value)
    with pytest.raises(ValidationError):
        make_today_action(window_start=value)
    with pytest.raises(ValidationError):
        make_today_action(window_end=value)
    with pytest.raises(ValidationError):
        RescheduleOffer(earliest_start=value)


def test_planned_minutes_limits() -> None:
    for value in (5, 180):
        make_today_action(planned_minutes=value)
    for value in (4, 181):
        with pytest.raises(ValidationError):
            make_today_action(planned_minutes=value)


def test_fallback_minutes_limits() -> None:
    for value in (5, 30):
        make_policy_inputs(fallback_minutes=value)
    for value in (4, 31):
        with pytest.raises(ValidationError):
            make_policy_inputs(fallback_minutes=value)


def test_window_must_end_after_it_starts() -> None:
    with pytest.raises(ValidationError):
        make_today_action(window_start=time(9), window_end=time(9))


@pytest.mark.parametrize(
    "overrides", [{"last_response_today": "skipped"}, {"previous_status": "missed"}]
)
def test_unknown_statuses_are_rejected(overrides: dict[str, object]) -> None:
    with pytest.raises(ValidationError):
        make_policy_inputs(**overrides)


def test_types_are_frozen() -> None:
    with pytest.raises(ValidationError):
        make_policy_inputs().paused = True


def test_times_serialise_as_hh_mm() -> None:
    dumped = make_policy_inputs().model_dump(mode="json")

    assert dumped["local_date"] == "2027-01-04"
    assert dumped["local_time"] == "12:00"
    assert dumped["today"]["window_start"] == "07:00"
    assert dumped["today"]["window_end"] == "09:00"
    assert RESCHEDULE_OFFER.model_dump(mode="json") == {"earliest_start": "12:15"}
