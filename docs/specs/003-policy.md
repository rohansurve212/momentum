# Spec 003: Decision policy v0.1

Status: draft for review
Week: 2 (slices W1-W2; see `docs/specs/week2-slices.md`)
Related: design doc (decision policy), spec 001 (decisions table), spec 004 (today view and check-ins)

## Goal

A pure function that decides what the today view should offer, given the user's situation. It is the only place these rules live. Later weeks (nudges, the AI parser, the weekly agent) call the same function, so its rules, inputs and reason codes must be stable and testable.

## Non-goals

- No database, routes, UI or LLM (spec 004 calls it; hard rule 1 keeps it pure).
- No proactive nudges, quiet hours or daily caps. They apply only to scheduled decision points (Week 3); every decision in Week 2 is triggered by the user opening the app or checking in.
- No free-text input (Week 5).

## Where the code lives

- `backend/app/policy/decide.py`: `POLICY_VERSION`, `decide(inputs) -> PolicyDecision`, `inputs_hash(inputs) -> str`.
- `backend/app/schemas/policy.py`: `PolicyInputs`, `TodayAction`, `Offer`, `PolicyDecision`. Imports only Pydantic and the standard library.
- The "Pure policy" import contract already covers `app.policy`.

`POLICY_VERSION = "0.1.0"`. Every change to a rule, an input or a reason code bumps it (hard rule 1): patch for a wording-free fix, minor for a new or changed rule.

## Inputs

`PolicyInputs` (frozen):

| Field | Type | Meaning |
| --- | --- | --- |
| `local_date` | date | Today in the user's time zone |
| `local_time` | time | Now in the user's time zone, minute precision |
| `paused` | bool | The user has an active pause of any reason |
| `today` | `TodayAction` or null | Today's effective planned action (spec 004), or null if nothing is planned |
| `last_response_today` | `done`, `shorter`, `later`, `rest`, `not_now` or null | The latest check-in response for today's action, if any |
| `previous_status` | planned-action status or null | Status of the most recent effective planned action before today, or null if there is none |
| `fallback_activity` | str | The user's plan B activity |
| `fallback_minutes` | int | The user's plan B minutes (5-30) |

`TodayAction`: `id`, `activity`, `planned_minutes`, `window_start`, `window_end`, `status`.

## Outputs

`PolicyDecision` (frozen):

| Field | Meaning |
| --- | --- |
| `action` | One of spec 001's values: `pause`, `no_action`, `offer_shorter`, `offer_reschedule`, `offer_restart`, `remind_plan` |
| `reason_code` | Why (table below). Lowercase snake_case, stable: the frontend picks its wording by code |
| `offer` | Null, or the concrete suggestion: `{"activity", "minutes"}` for `offer_shorter` and `offer_restart`; `{"earliest_start"}` (HH:MM) for `offer_reschedule` |
| `policy_version` | `POLICY_VERSION` |

## Rules (first match wins)

| # | Condition | Action | Reason code | Offer |
| --- | --- | --- | --- | --- |
| 1 | `paused` | `pause` | `paused` | none |
| 2 | `today` is null | `no_action` | `nothing_planned` | none |
| 3 | `today.status` is `done` or `shortened` | `no_action` | `done_today` | none |
| 4 | `today.status` is `rest` | `no_action` | `rest_today` | none |
| 5 | `last_response_today` is `not_now` and `fallback_minutes < today.planned_minutes` | `offer_shorter` | `not_now_try_plan_b` | plan B activity and minutes |
| 6 | `last_response_today` is `not_now` and `local_time` is at least 30 minutes before midnight | `offer_reschedule` | `not_now_try_later` | `earliest_start` = the next quarter hour strictly after `local_time` (12:00 gives 12:15) |
| 7 | `last_response_today` is `not_now` | `no_action` | `not_now_end_of_day` | none |
| 8 | `previous_status` is `unknown` or `skipped`, and `last_response_today` is null | `offer_restart` | `restart_after_miss` | today's activity, at the smaller of `today.planned_minutes` and `fallback_minutes` |
| 9 | otherwise | `remind_plan` | `planned_today` | none |

Notes:

- Rule 1 comes first, so a pause always wins (hard rule 6). The policy never suggests activity while paused.
- Rule 8 offers a smaller first step after a miss, never a catch-up: it never plans more than today's minutes.
- `later` as the last response falls through to rule 9: the action is still planned, at its new time.
- The policy never raises minutes above `today.planned_minutes`.

## Inputs hash

`inputs_hash(inputs)` is the lowercase hex SHA-256 of the inputs serialised as JSON with ISO dates and `HH:MM` times. The exact form is `json.dumps` with `sort_keys=True`, `separators=(",", ":")` and `ensure_ascii=False`, encoded as UTF-8. Equal inputs give equal hashes. It is stored in `decisions.inputs_hash`, so any decision can be replayed and checked.

## Schema change (spec 001)

Decisions are also recorded when the today view first works out what to show (spec 004), which is neither a check-in nor a scheduled point. Revision `0005_decision_trigger_today_view` widens `ck_decisions_trigger_type` to (`checkin`, `scheduled_point`, `today_view`). Spec 001's `decisions` table is updated to match.

## Tests

Write these first (as in S7), then implement:

1. One hand-written test per rule, including the boundary of each condition (rule 5 with plan B equal to planned minutes; rule 6 at exactly 30 minutes before midnight; rule 8 with a `later` response today).
2. Rule order: a paused user with a missed previous day gets `pause`; a done user with `not_now` earlier today gets `done_today`.
3. Hypothesis properties over valid inputs:
   - `decide` is deterministic and never raises;
   - `paused` always gives `pause`;
   - no offer's minutes ever exceed `today.planned_minutes`;
   - `offer` is present exactly for `offer_shorter`, `offer_reschedule` and `offer_restart`;
   - `policy_version` always equals `POLICY_VERSION`;
   - equal inputs give equal hashes, and changing any field changes the hash.
4. The migration round trip and `alembic check` still pass with revision 0005.

## Open questions

- v0.2 candidate: rule 5 could require at least `fallback_minutes` before midnight, so plan B isn't offered when it can't be finished. Rule 6 likewise: a not_now at 23:30 offers 23:45; v0.2 could require earliest_start + planned_minutes ≤ midnight.
- v0.2 candidate: should unplanned activity since the last planned session cancel the restart offer (rule 8)?

## Acceptance criteria

- [ ] `decide`, `inputs_hash` and `POLICY_VERSION` exist in `app/policy/decide.py`, with no clock reads and no imports outside the standard library and `app.schemas`
- [ ] Every rule and property test passes
- [ ] Revision 0005 widens the trigger CHECK; round trip and `alembic check` pass
- [ ] `make lint` and `make test` are green
