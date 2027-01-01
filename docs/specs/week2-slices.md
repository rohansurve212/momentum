# Week 2 slices

Specs 003 (decision policy) and 004 (today view, check-ins, planning next week) describe Week 2. This file breaks the work into 9 slices, one branch and one pull request each. The routine is the same as Week 1 (`docs/week1-guide.md`): plan mode, review the plan, build, check yourself, commit, pull request, merge.

**Size budget:** about 300 changed lines of application code per slice. Screen slices have run 30-60% over, so ask for a split up front if the estimate is over 300.

**Rules for every slice:** build only what the slice lists; specs 002 (conventions), 003 and 004 are the source of truth; `make lint` and `make test` green before the pull request.

## Order at a glance

| # | Slice | Spec | Depends on |
| --- | --- | --- | --- |
| W1 | Policy types, `POLICY_VERSION`, revision 0005 | 003 | - |
| W2 | `decide()` and `inputs_hash`, tests first | 003 | W1 |
| W3 | `GET /api/today`: effective plan, unknown marking, decision recording; the `new-tool` skill | 004 | W2 |
| W4 | `POST /api/checkins`: done, rest, not now, change of mind, `day_closed` | 004 | W3 |
| W5 | Check-ins: shorter, later, unplanned activity | 004 | W4 |
| W6 | Plan next week: `build_week_plan`, preview and confirm | 004 | W3 |
| W7 | Today screen: card, Done, Rest, Not now, change my answer | 004 | W4 |
| W8 | Today screen: Shorter, Later, unplanned activity, week list | 004 | W5, W7 |
| W9 | Plan next week screen and banner | 004 | W6, W8 |

W6 only needs W3, so it can be done any time after W3.

---

## W1: Policy types, POLICY_VERSION, revision 0005

**Spec 003 sections:** Where the code lives, Inputs, Outputs, Schema change.

**In scope:** `app/schemas/policy.py` (`PolicyInputs`, `TodayAction`, `Offer`, `PolicyDecision`); `app/policy/decide.py` with `POLICY_VERSION = "0.1.0"` and stubs for `decide` and `inputs_hash` that raise `NotImplementedError`; revision `0005_decision_trigger_today_view` (`down_revision = "0004_plans_checkins_decisions"`) widening the trigger CHECK, and the model updated to match.

**Tests:** schema validation of the types; migration round trip and `alembic check`; a `today_view` decision is accepted, an unknown trigger rejected by the named constraint.

## W2: decide() and inputs_hash, tests first

**Spec 003 sections:** Rules, Inputs hash, Tests.

**How:** ask for the hand-written rule tests and the Hypothesis properties first, as a table of inputs and expected outputs, and check them by hand (especially the boundaries of rules 5, 6 and 8 and the rule-order cases). Then implement.

**Done when:** spec 003's acceptance criteria are all met.

## W3: GET /api/today

**Spec 004 sections:** Concepts (effective plan, today, becoming unknown, recording decisions), `GET /api/today`, Code layout.

**In scope:** `app/tools/today.py` (`get_today` and its helpers), `app/schemas/today.py`, `app/api/today.py`. `this_week`, `next_session` and `can_plan_next_week` included. Write the `new-tool` skill in `.claude/skills/new-tool/SKILL.md` while adding this first Week 2 tool: the steps for a new tool (schema, tool, one commit, route, error mapping, tests), drawn from how Week 1's tools were built.

**Tests:** spec 004 backend tests 1, 2, 9 (today-view part) and 10.

## W4: POST /api/checkins, part 1

**Spec 004 sections:** "Check-ins are history; status is the latest outcome", `POST /api/checkins` (rows `done`, `rest`, `not_now`), new error codes.

**In scope:** `record_checkin` for `done` (with optional minutes), `rest` and `not_now`; ownership and date rules (404, `day_closed`); the decision recorded per check-in; the today payload as the response. Add `day_closed` to spec 002's error table and `errors.py`.

**Tests:** spec 004 backend tests 3 (these responses), 4, 5 (these responses), 6, 8 and 9 (check-in part).

## W5: Check-ins, part 2

**Spec 004 sections:** `POST /api/checkins` rows `shorter`, `later` and unplanned `done`.

**In scope:** `shorter` (required minutes below planned), `later` (moves the window; validation against now and midnight), unplanned activity (no planned action).

**Tests:** spec 004 backend tests 3 (these responses), 5 (these responses) and 7, with time frozen for `later`.

## W6: Plan next week (backend)

**Spec 004 sections:** Planning next week, new error codes.

**In scope:** `build_week_plan` (tests first, hand-checked); `app/tools/plan.py` with `preview_next_week` and `confirm_next_week`, reusing S10's confirm checks; the two routes; `plan_not_due` in spec 002's table and `errors.py`. Move the S10 plan helpers out of `tools/onboarding.py` into `tools/plan.py` if it helps, as a separate first commit with no behaviour change.

**Tests:** spec 004 backend tests 11 and 12.

## W7: Today screen, part 1

**Spec 004 sections:** Today screen (header, paused state, the card table, Done, Change my answer).

**In scope:** `src/api/today.ts`, `src/pages/Today.tsx` replacing S13's home at `/`, the card for every reason code, the Done (with optional minutes), Rest and Not now buttons, Change my answer, the paused state (S13's clear checkbox moves here).

**Tests:** spec 004 frontend test 1, and test 2 for Done, Rest and Not now.

## W8: Today screen, part 2

**Spec 004 sections:** Today screen (Shorter / I did plan B, Later / Pick a time, I did something anyway, This week).

**In scope:** the shorter form (plan B one tap or chosen minutes), the later time picker, unplanned activity, the week list with non-shaming wording.

**Tests:** the rest of spec 004 frontend tests 2 and 3.

## W9: Plan next week screen

**Spec 004 sections:** Planning next week, Today screen ("Plan next week").

**In scope:** the banner on the today screen when `can_plan_next_week` is true; `src/pages/PlanNextWeek.tsx` reusing S13's plan preview components against the next-week endpoints; returning to the today screen after confirming.

**Tests:** the banner appears only when due; preview, edit, confirm and `plan_stale` handling.

**Done when:** spec 004's acceptance criteria are all met, including a few days of real daily use. This completes Week 2.
