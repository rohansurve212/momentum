"""Spec 003: one hand-written case per rule, its boundaries, the rule order and the hash."""

import hashlib
from datetime import time

import pytest

from app.policy.decide import POLICY_VERSION, decide, inputs_hash
from app.schemas.policy import ActivityOffer, Offer, PolicyDecision, RescheduleOffer
from tests.unit.factories import make_policy_inputs, make_today_action


def restart(minutes: int) -> tuple[str, str, Offer]:
    # Restart keeps today's activity, not plan B's.
    return "offer_restart", "restart_after_miss", ActivityOffer(activity="yoga", minutes=minutes)


def later_at(value: str) -> tuple[str, str, Offer]:
    offer = RescheduleOffer(earliest_start=time.fromisoformat(value))
    return "offer_reschedule", "not_now_try_later", offer


PAUSED = ("pause", "paused", None)
NOTHING = ("no_action", "nothing_planned", None)
DONE = ("no_action", "done_today", None)
REST = ("no_action", "rest_today", None)
PLAN_B = (
    "offer_shorter",
    "not_now_try_plan_b",
    ActivityOffer(activity="walking", minutes=10),
)
END_OF_DAY = ("no_action", "not_now_end_of_day", None)
PLANNED = ("remind_plan", "planned_today", None)

NOT_NOW = {"last_response_today": "not_now"}
# Today's session is no longer than plan B, so rule 5 cannot match.
NOT_NOW_SHORT = NOT_NOW | {"planned_minutes": 10}
MISSED = {"previous_status": "unknown"}

TODAY_FIELDS = ("status", "planned_minutes")


def case(name: str, expected: tuple[str, str, Offer | None], **changes: object) -> object:
    return pytest.param(changes, expected, id=name)


CASES = [
    case("r1-paused", PAUSED, paused=True),
    case("r1-before-r2", PAUSED, paused=True, today=None),
    case("r1-before-r3", PAUSED, paused=True, status="done"),
    case("r1-before-r5", PAUSED, paused=True, **NOT_NOW),
    case("r1-before-r8", PAUSED, paused=True, **MISSED),
    case("r2-nothing-planned", NOTHING, today=None),
    case("r2-before-r8", NOTHING, today=None, **MISSED),
    case("r3-done", DONE, status="done", last_response_today="done"),
    case("r3-shortened", DONE, status="shortened", last_response_today="shorter"),
    case("r3-before-r5", DONE, status="done", **NOT_NOW),
    case("r3-before-r8", DONE, status="done", **MISSED),
    case("r4-rest", REST, status="rest", last_response_today="rest"),
    case("r4-before-r5", REST, status="rest", **NOT_NOW),
    case("r4-before-r8", REST, status="rest", **MISSED),
    case("r5-plan-b", PLAN_B, **NOT_NOW),
    case("r5-just-inside", PLAN_B, planned_minutes=11, **NOT_NOW),
    case("r5-equal-minutes", later_at("12:15"), **NOT_NOW_SHORT),
    case("r5-plan-b-longer", later_at("12:15"), planned_minutes=5, **NOT_NOW),
    case("r5-before-r6", PLAN_B, local_time=time(23, 45), **NOT_NOW),
    case("r5-before-r8", PLAN_B, **NOT_NOW, **MISSED),
    case("r6-start-of-day", later_at("00:15"), local_time=time(0, 0), **NOT_NOW_SHORT),
    case("r6-round-up", later_at("12:15"), local_time=time(12, 1), **NOT_NOW_SHORT),
    case("r6-exact-quarter", later_at("12:30"), local_time=time(12, 15), **NOT_NOW_SHORT),
    case("r6-past-quarter", later_at("12:30"), local_time=time(12, 16), **NOT_NOW_SHORT),
    case("r6-just-inside", later_at("23:30"), local_time=time(23, 29), **NOT_NOW_SHORT),
    case("r6-exactly-30-min", later_at("23:45"), local_time=time(23, 30), **NOT_NOW_SHORT),
    case("r7-just-outside-r6", END_OF_DAY, local_time=time(23, 31), **NOT_NOW_SHORT),
    case("r7-last-minute", END_OF_DAY, local_time=time(23, 59), **NOT_NOW_SHORT),
    case("r6-before-r8", later_at("12:15"), previous_status="skipped", **NOT_NOW_SHORT),
    case("r8-unknown", restart(10), **MISSED),
    case("r8-skipped", restart(10), previous_status="skipped"),
    case("r8-equal-minutes", restart(10), planned_minutes=10, **MISSED),
    case("r8-today-shorter", restart(5), planned_minutes=5, **MISSED),
    case("r8-later-today", PLANNED, last_response_today="later", **MISSED),
    case("r8-needs-no-response", PLANNED, last_response_today="done", **MISSED),
    case("r9-planned", PLANNED),
    *[
        case(f"r9-previous-{status}", PLANNED, previous_status=status)
        for status in ("done", "shortened", "rest", "planned", "rescheduled")
    ],
    case("r9-later", PLANNED, last_response_today="later"),
    *[
        case(f"r9-today-{status}", PLANNED, status=status)
        for status in ("rescheduled", "skipped", "unknown")
    ],
]


@pytest.mark.parametrize(("changes", "expected"), CASES)
def test_rules(changes: dict[str, object], expected: tuple[str, str, Offer | None]) -> None:
    today_changes = {key: value for key, value in changes.items() if key in TODAY_FIELDS}
    overrides = {key: value for key, value in changes.items() if key not in TODAY_FIELDS}
    if today_changes:
        overrides["today"] = make_today_action(**today_changes)
    action, reason_code, offer = expected

    assert decide(make_policy_inputs(**overrides)) == PolicyDecision.model_validate(
        {
            "action": action,
            "reason_code": reason_code,
            "offer": offer,
            "policy_version": POLICY_VERSION,
        }
    )


# The exact text that gets hashed. Stored hashes depend on it, so it must never drift.
BASE_JSON = (
    '{"fallback_activity":"walking","fallback_minutes":10,"last_response_today":null,'
    '"local_date":"2027-01-04","local_time":"12:00","paused":false,"previous_status":null,'
    '"today":{"activity":"yoga","id":"00000000-0000-0000-0000-000000000001",'
    '"planned_minutes":20,"status":"planned","window_end":"09:00","window_start":"07:00"}}'
)
NOTHING_PLANNED_JSON = (
    '{"fallback_activity":"walking","fallback_minutes":10,"last_response_today":null,'
    '"local_date":"2027-01-04","local_time":"12:00","paused":false,"previous_status":null,'
    '"today":null}'
)


def sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


@pytest.mark.parametrize(
    ("overrides", "canonical"),
    [
        pytest.param({}, BASE_JSON, id="base"),
        pytest.param({"today": None}, NOTHING_PLANNED_JSON, id="nothing-planned"),
        pytest.param(
            {"fallback_activity": "нордік 走"},
            BASE_JSON.replace('"walking"', '"нордік 走"'),
            id="non-ascii",
        ),
    ],
)
def test_hash_is_sha256_of_the_canonical_json(overrides: dict[str, object], canonical: str) -> None:
    assert inputs_hash(make_policy_inputs(**overrides)) == sha256(canonical)


def test_equal_inputs_give_the_same_lowercase_hex_hash() -> None:
    first, second = make_policy_inputs(), make_policy_inputs()

    assert first is not second
    assert inputs_hash(first) == inputs_hash(second)
    assert len(inputs_hash(first)) == 64
    assert set(inputs_hash(first)) <= set("0123456789abcdef")
