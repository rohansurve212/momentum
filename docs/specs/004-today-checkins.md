# Spec 004: Today view, check-ins and planning next week

Status: draft for review
Week: 2 (slices W3-W9; see `docs/specs/week2-slices.md`)
Related: spec 001 (data model), spec 002 (onboarding, conventions, error shape), spec 003 (policy)

## Goal

After onboarding, the home screen becomes the today view: today's planned action, what the policy suggests, and one-tap check-ins. Users can change their mind until midnight, record unplanned activity, and plan the next week when the current plan runs out. From the end of Week 2, the developer uses the app daily.

## Non-goals

- No nudges, scheduler or email (Week 3). No free-text check-ins (Week 5). No weekly stats (Week 4).
- No moving a session to another day ("Later" means later today only).
- No editing a confirmed plan, other than check-ins and "Later".

## Conventions

Spec 002's conventions apply unchanged: thin routes, one tool per route, the error shape, wire formats, strict types, no echoed values, logging rules, one commit per tool (hard rule 9), and locking the user row for state changes. All endpoints require sign-in and `onboarding_step = complete` (otherwise 409 `wrong_step`).

## Concepts

### Effective plan

Plans are versioned (spec 001, OQ-2). For any date, the **effective planned action** is the row with the highest `plan_version` that has that date. "Today's action" is the effective planned action for today's local date, or none.

### Today

`today_local` and `local_time` come from `utc_now()` in the user's time zone, as in S10.

### Becoming unknown

Whenever `GET /api/today` runs, every effective planned action dated before today with status `planned` is set to `unknown` (a Core `UPDATE` that also sets `updated_at`). This replaces a nightly job until Week 3.

### Check-ins are history; status is the latest outcome

Every check-in is stored as a new `checkins` row (append-only). A planned action's status follows the latest check-in for it:

| Response | Status becomes | Other effect |
| --- | --- | --- |
| `done` | `done` | `actual_minutes` defaults to `planned_minutes` |
| `shorter` | `shortened` | `actual_minutes` required, 1 to `planned_minutes` - 1 |
| `rest` | `rest` | none |
| `later` | stays or returns to `planned` | the action's window moves to the new window |
| `not_now` | stays or returns to `planned` | none |

Changing your mind is allowed until midnight local time: a later check-in for the same action simply wins. Check-ins for an action dated before today return 409 `day_closed`.

### Recording decisions

- After every check-in, the tool calls `decide()` and records a decision with `trigger_type = checkin` and the new `checkin_id`.
- When `GET /api/today` runs, it calls `decide()`. It records a decision with `trigger_type = today_view` only if the latest decision for today's action (or, with no action, the latest for the user today) differs in `action`, `reason_code` or `policy_version`. Refreshing the page therefore records nothing new.
- `inputs_hash` comes from spec 003.

## Endpoints

### `GET /api/today`

This GET writes (unknown marking and a decision) without the CSRF header. That is accepted: a cross-site request can only cause what the user's next visit would cause anyway.

Marks past days unknown, works out the effective plan, calls `decide()`, records a decision if needed (one commit), and returns:

```json
{
  "local_date": "2026-12-31",
  "today": {"id": "uuid", "activity": "walking", "planned_minutes": 20,
            "window": {"start": "07:00", "end": "09:00"}, "status": "planned"},
  "decision": {"action": "offer_restart", "reason_code": "restart_after_miss",
               "offer": {"activity": "walking", "minutes": 10}},
  "fallback": {"activity": "walking", "minutes": 10},
  "is_paused": false,
  "this_week": [{"id": "uuid", "local_date": "2026-12-29", "activity": "yoga",
                 "planned_minutes": 20, "status": "unknown"}],
  "next_session": {"local_date": "2027-01-02", "activity": "yoga"},
  "can_plan_next_week": false
}
```

- `today` is null when nothing is planned today.
- `this_week` lists the effective actions in today's Monday-Sunday week, by date.
- `next_session` is the first effective action after today, or null.
- `can_plan_next_week` is true when there is no effective action after the coming Sunday (see "Planning next week").

### `POST /api/checkins`

Body (one shape; fields depend on `response`):

```json
{"planned_action_id": "uuid", "response": "later", "actual_minutes": null,
 "new_window": {"start": "18:00", "end": "19:00"}}
```

| Response | `planned_action_id` | `actual_minutes` | `new_window` |
| --- | --- | --- | --- |
| `done` | required (today's action) | optional, 1-300 | not allowed |
| `shorter` | required | required, 1 to planned - 1 | not allowed |
| `later` | required | not allowed | required: `HH:MM`, end after start, start not earlier than now (rounded down to the minute), end before midnight |
| `rest` | required | not allowed | not allowed |
| `not_now` | required | not allowed | not allowed |
| `done` with no action (unplanned activity) | null | required, 1-300 | not allowed |

Rules:

- `planned_action_id` must be the user's own effective action for **today** (another user's id, an older plan version, or a future date returns 404 `not_found`; a past date returns 409 `day_closed`).
- Unplanned activity: `response` must be `done`, and it is stored with `planned_action_id = NULL`, `source = button`. It changes no planned action.
- All check-ins use `source = button`.
- Check-ins are allowed while paused: users can still record what they did. The policy still suggests nothing.
- Response: the same body as `GET /api/today`, so the screen updates in one round trip.

Errors: 422 `validation_error` (with `loc`), 404 `not_found`, 409 `day_closed`, 409 `wrong_step`.

### Planning next week

- Pure function `build_week_plan(profile, week_start) -> list[PlannedActionDraft]` in `app/policy/plan_template.py`: the S7 rules 2, 3, 5, 6 and 7 applied to the Monday-Sunday week starting `week_start` (no range extension; at most 5 sessions; rotation starts with the first activity).
- **Next week** is the Monday after the last effective planned date, or the Monday after today if that is later.
- `can_plan_next_week` is true when no effective action exists after the coming Sunday.
- `POST /api/plan/next/preview` (no body): 409 `plan_not_due` if `can_plan_next_week` is false; otherwise `{range, activities, sessions}` in S10's shape, for next week. Saves nothing.
- `POST /api/plan/next/confirm` with `{"sessions": [...]}`: the same checks and errors as S10's confirm (including `plan_stale` and `loc` per session), against next week's range. Saves the sessions with `plan_version = current max + 1`, status `planned`, one commit, and returns the today payload.

### New error codes (add to spec 002's table)

| Code | Status | When |
| --- | --- | --- |
| `day_closed` | 409 | A check-in for an action dated before today |
| `plan_not_due` | 409 | Planning next week while future sessions still exist |

## Today screen (frontend, at `/`)

Replaces S13's home screen for users at `complete`.

- **Header:** the date ("Thursday 31 December") and the sign-out button.
- **Paused:** the paused message and the clear checkbox from S13 (unchanged behaviour). No suggestion card. The "I did something anyway" button stays available.
- **Today card,** by `decision.reason_code`:

| Reason code | Card says | Buttons |
| --- | --- | --- |
| `planned_today` | "Today: 20-minute walk, 07:00-09:00" | Done · Shorter · Later · Rest · Not now |
| `restart_after_miss` | "Fresh start: how about a 10-minute walk today?" | Done · Shorter · Later · Rest · Not now |
| `not_now_try_plan_b` | "No problem. Could you do your plan B: a 10-minute walk?" | I did plan B · Later · Rest |
| `not_now_try_later` | "No problem. Want to do it later today?" | Pick a time · Rest |
| `not_now_end_of_day` | "That's fine. Rest up; tomorrow is a new day." | Rest |
| `done_today` | "Done today. Nice work." | Change my answer |
| `rest_today` | "Rest day. Enjoy it." | Change my answer |
| `nothing_planned` | "Nothing planned today. Next: Saturday, yoga." | I did something anyway |

- **Done:** one tap, then an optional "How many minutes?" (prefilled with the planned minutes).
- **Shorter / I did plan B:** offers plan B as one tap, or "choose minutes" (1 to planned - 1).
- **Later / Pick a time:** a start and end time later today (defaults: the next quarter hour, plus the planned minutes).
- **Change my answer:** shows the full button row again.
- **This week:** a compact list of the week's sessions with their status (done, shortened, rest, planned, missed for `unknown`). The wording never shames: "missed" is shown plainly, with no streaks or red counts.
- **Plan next week:** when `can_plan_next_week` is true, a banner "Plan next week" opens a preview screen that reuses S13's plan preview components and confirms to `/api/plan/next/confirm`.
- **I did something anyway:** on days with nothing planned, and while paused: asks for minutes and records an unplanned `done`.

Accessibility and behaviour follow S11-S13: labelled controls, keyboard use, visible focus, `role="status"` for loading, errors beside fields, and `wrong_step` handled by the guard.

## Code layout

- `app/tools/today.py`: `get_today`, `record_checkin`, the effective-plan and unknown helpers, decision recording.
- `app/tools/plan.py`: `preview_next_week`, `confirm_next_week`. Move the S10 plan helpers here from `tools/onboarding.py` if that keeps the file manageable.
- `app/api/today.py` (`/api/today`, `/api/checkins`) and new routes in `app/api/plan.py`.
- `app/schemas/today.py`.
- Frontend: `src/api/today.ts`, `src/pages/Today.tsx`, components for the card, the check-in forms and the week list, `src/pages/PlanNextWeek.tsx`.

## Tests

Backend:

1. Effective plan: with versions 1 and 2 overlapping a date, version 2's row is used.
2. Past `planned` actions become `unknown` on `GET /api/today`; future ones don't; refreshing changes nothing.
3. Each response's status mapping, including `later` moving the window and `not_now` keeping `planned`.
4. Change of mind: `done` then `rest` gives `rest`; both check-ins are stored.
5. Each validation rule in the check-in table (missing or forbidden fields, a `later` start in the past or crossing midnight, minutes out of range).
6. 404 for another user's action, an older version's row and a future date; 409 `day_closed` for a past date.
7. Unplanned activity stored with no planned action; it changes no status.
8. Check-ins while paused are stored; the decision stays `pause`.
9. Decisions: one per check-in (with `checkin_id`); `GET /api/today` records only when the decision changes; `inputs_hash` matches spec 003.
10. "Today" follows the user's time zone when the UTC date differs.
11. `build_week_plan`: hand-written cases and properties (at most 5, preferred days only, minutes, rotation).
12. Next week: `can_plan_next_week` boundaries, `plan_not_due`, preview saves nothing, confirm saves version max + 1 and the today payload reflects it, the S10 confirm errors apply.

Frontend:

1. The card shows the right wording and buttons for each reason code.
2. Done, Shorter (plan B and chosen minutes), Later, Rest and Not now send the right bodies and update the screen from the response.
3. Change my answer, unplanned activity, the paused state, the week list (missed shown without shaming) and the plan-next-week banner.

## Acceptance criteria

- [ ] After onboarding, `/` shows today's action and a suggestion from the policy, in a desktop browser and the phone-size view
- [ ] Every check-in works, can be changed until midnight, and is stored; yesterday's untouched session shows as missed today and triggers a fresh-start offer
- [ ] Unplanned activity can be recorded
- [ ] When the plan runs out, "Plan next week" previews and confirms a new week
- [ ] Every decision is recorded with its reason code, policy version and inputs hash
- [ ] `make lint` and `make test` are green; CI is green
