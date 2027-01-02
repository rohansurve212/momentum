"""Spec 003: policy properties over valid inputs, including contradictory combinations."""

import uuid
from collections.abc import Callable
from datetime import date, time, timedelta
from typing import Any, get_args

from hypothesis import given
from hypothesis import strategies as st

from app.policy.decide import POLICY_VERSION, decide, inputs_hash
from app.schemas.policy import (
    ActivityOffer,
    CheckinResponse,
    PlannedActionStatus,
    PolicyInputs,
    RescheduleOffer,
    TodayAction,
)

OFFER_ACTIONS = {"offer_shorter", "offer_reschedule", "offer_restart"}
RESPONSES = [None, *get_args(CheckinResponse)]
STATUSES = list(get_args(PlannedActionStatus))


def minutes_of(value: time) -> int:
    return value.hour * 60 + value.minute


def to_time(minutes: int) -> time:
    return time(*divmod(minutes, 60))


# Weighted towards the rule 6 boundary and quarter hours.
local_times = st.one_of(
    st.sampled_from([time(0), time(12), time(12, 15), time(23, 29), time(23, 30), time(23, 31)]),
    st.integers(0, 24 * 60 - 1).map(to_time),
)

# Kept a minute clear of both midnights, so a window edge can always be moved outwards.
windows = st.lists(st.integers(1, 24 * 60 - 2), min_size=2, max_size=2, unique=True).map(
    lambda pair: (to_time(min(pair)), to_time(max(pair)))
)

today_actions = st.builds(
    lambda window, **values: TodayAction(window_start=window[0], window_end=window[1], **values),
    window=windows,
    id=st.uuids(),
    activity=st.text(max_size=30),
    # Half the draws are near plan B's range, where rules 5 and 8 change.
    planned_minutes=st.one_of(st.integers(5, 31), st.integers(5, 180)),
    status=st.sampled_from(["planned", "planned", "planned", *STATUSES]),
)

policy_inputs = st.builds(
    PolicyInputs,
    local_date=st.dates(min_value=date(2000, 1, 1), max_value=date(2100, 12, 31)),
    local_time=local_times,
    paused=st.booleans(),
    today=st.none() | today_actions,
    last_response_today=st.sampled_from(["not_now", *RESPONSES]),
    previous_status=st.sampled_from(RESPONSES[:1] + STATUSES),
    fallback_activity=st.text(max_size=30),
    fallback_minutes=st.integers(5, 30),
)


@given(policy_inputs)
def test_decide_is_deterministic_and_never_raises(inputs: PolicyInputs) -> None:
    assert decide(inputs) == decide(inputs.model_copy(deep=True))


@given(policy_inputs)
def test_paused_always_pauses(inputs: PolicyInputs) -> None:
    decision = decide(PolicyInputs.model_validate(inputs.model_dump() | {"paused": True}))

    assert (decision.action, decision.reason_code, decision.offer) == ("pause", "paused", None)


@given(policy_inputs)
def test_offered_minutes_never_exceed_todays_or_plan_b(inputs: PolicyInputs) -> None:
    offer = decide(inputs).offer

    if isinstance(offer, ActivityOffer):
        assert inputs.today is not None
        assert offer.minutes <= inputs.today.planned_minutes
        assert offer.minutes <= inputs.fallback_minutes


@given(policy_inputs)
def test_offer_is_present_exactly_for_offer_actions(inputs: PolicyInputs) -> None:
    decision = decide(inputs)

    assert (decision.offer is not None) == (decision.action in OFFER_ACTIONS)


@given(policy_inputs)
def test_the_policy_version_is_recorded(inputs: PolicyInputs) -> None:
    assert decide(inputs).policy_version == POLICY_VERSION


@given(policy_inputs)
def test_reschedule_starts_on_the_next_quarter_hour(inputs: PolicyInputs) -> None:
    offer = decide(inputs).offer

    if isinstance(offer, RescheduleOffer):
        assert offer.earliest_start.minute % 15 == 0
        assert 1 <= minutes_of(offer.earliest_start) - minutes_of(inputs.local_time) <= 15


@given(policy_inputs)
def test_equal_inputs_give_equal_hashes(inputs: PolicyInputs) -> None:
    assert inputs_hash(inputs) == inputs_hash(PolicyInputs.model_validate(inputs.model_dump()))


def following(options: list[Any], value: Any) -> Any:
    return options[(options.index(value) + 1) % len(options)]


# One change per field, each giving a different but still valid value.
Change = Callable[[Any], Any]
INPUT_CHANGES: dict[str, Change] = {
    "local_date": lambda v: v + timedelta(days=1),
    "local_time": lambda v: to_time((minutes_of(v) + 1) % (24 * 60)),
    "paused": lambda v: not v,
    "today": lambda v: None if v else TodayAction.model_validate(EXAMPLE_ACTION),
    "last_response_today": lambda v: following(RESPONSES, v),
    "previous_status": lambda v: following([None, *STATUSES], v),
    "fallback_activity": lambda v: v + "x",
    "fallback_minutes": lambda v: following(list(range(5, 31)), v),
}
TODAY_CHANGES: dict[str, Change] = {
    "id": lambda v: uuid.UUID(int=v.int ^ 1),
    "activity": lambda v: v + "x",
    "planned_minutes": lambda v: following(list(range(5, 181)), v),
    "window_start": lambda v: to_time(minutes_of(v) - 1),
    "window_end": lambda v: to_time(minutes_of(v) + 1),
    "status": lambda v: following(STATUSES, v),
}
EXAMPLE_ACTION = {
    "id": uuid.UUID(int=1),
    "activity": "yoga",
    "planned_minutes": 20,
    "window_start": time(7),
    "window_end": time(9),
    "status": "planned",
}


def test_every_field_has_a_change() -> None:
    assert set(INPUT_CHANGES) == set(PolicyInputs.model_fields)
    assert set(TODAY_CHANGES) == set(TodayAction.model_fields)


@given(policy_inputs, today_actions)
def test_changing_any_field_changes_the_hash(inputs: PolicyInputs, action: TodayAction) -> None:
    original = inputs_hash(inputs)
    values = inputs.model_dump()

    for field, change in INPUT_CHANGES.items():
        changed = values | {field: change(values[field])}
        assert inputs_hash(PolicyInputs.model_validate(changed)) != original, field

    with_action = values | {"today": action.model_dump()}
    original = inputs_hash(PolicyInputs.model_validate(with_action))
    for field, change in TODAY_CHANGES.items():
        today = action.model_dump()
        today[field] = change(today[field])
        changed = values | {"today": today}
        assert inputs_hash(PolicyInputs.model_validate(changed)) != original, f"today.{field}"
