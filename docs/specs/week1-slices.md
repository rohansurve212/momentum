# Week 1 slices

Specs 001 v3 (data model) and 002 v3 (sign-in and onboarding) describe the whole of Week 1. This file breaks that work into 13 small slices. Each slice is one branch, one pull request and about one hour.

**Size budget per slice:** aim for under about 300 changed lines of application code, not counting tests, migration boilerplate or lockfiles. If Claude Code's plan goes well beyond that, ask it to propose a split before writing code.

**Rules for every slice**

- Build only what the slice lists. Everything else waits for its own slice, even if the spec describes it.
- Specs 001 v3 and 002 v3 are the source of truth for behaviour. A slice selects part of them and may narrow a spec's file boundaries to that part.
- The spec sections "Conventions", "Boundaries" and "Working approach" apply to every slice that touches that spec.
- Each slice ends with `make lint` and `make test` green, a pull request, green CI and a merge to `main`.

## Repository paths

Specs 001 v3 and 002 v3 use the repository's real paths: migrations in `backend/migrations/`, import-linter contracts in `backend/pyproject.toml`, three revisions (0002-0004, one per database slice), and the Week 0 health page replaced in S6.

## Order at a glance

| # | Slice | Spec | Depends on |
| --- | --- | --- | --- |
| S1 | Models base, `users`, `sessions` (revision 0002) | 001 | - |
| S2 | `profiles`, `pauses` (revision 0003) | 001 | S1 |
| S3 | `planned_actions`, `checkins`, `decisions` (revision 0004), drift and cascade tests | 001 | S2 |
| S4 | Error shape, CSRF check, settings, sessions, `/api/me`, logout | 002 Part 1 | S2 |
| S5 | Google login and callback, allowlist, failure codes | 002 Part 1 | S4 |
| S6 | Fetch wrapper, sign-in and not-invited screens | 002 Part 1 | S5 |
| S7 | Plan template, tests first | 002 Part 2 | - |
| S8 | Step gating, consent, readiness and clear | 002 Part 2 | S4 |
| S9 | Profile endpoint and validation | 002 Part 2 | S8 |
| S10 | Plan preview, confirm, current plan | 002 Part 2 | S3, S7, S9 |
| S11 | Step guard, consent and readiness screens | 002 Part 2 | S6, S8 |
| S12 | Profile screen | 002 Part 2 | S9, S11 |
| S13 | Plan preview screen and home placeholder | 002 Part 2 | S10, S12 |

S7 depends on nothing, so it fits any short session.

---

## S1: Models base, users and sessions (revision 0002)

**Spec 001 sections:** Conventions (including the naming convention), Where the code lives, tables `users` and `sessions`, Migration rules.

**In scope**
- `backend/app/models/base.py` (Base, naming convention, timestamp mixin), `user.py`, `session.py`, `__init__.py`.
- `backend/migrations/env.py`: `target_metadata = Base.metadata` if not already set.
- Revision `backend/migrations/versions/0002_users_sessions.py`, `down_revision` = `0001_initial` (the revision id in `0001_initial_empty_revision.py`).
- Add `app.models` to the forbidden modules of the "Data access only through tools" contract in `backend/pyproject.toml`.

**Tests (spec 001 "Tests required", for these two tables only):** 1 round trip, 2 `alembic check`, 3 CHECKs (`onboarding_step`, `email_lowercase`, `token_hash_format`, `expires_after_created`), 4 paired columns, 5 UNIQUE on `email`, `google_sub`, `token_hash`, 6 `onboarding_step` default and timestamps, 9 timestamps are UTC. Cascade: deleting a user with raw SQL deletes their sessions. Item 10 (import boundary) by hand.

## S2: profiles and pauses (revision 0003)

**Spec 001 sections:** tables `profiles` and `pauses`, Decisions OQ-1.

**In scope:** `profile.py`, `pause.py`; revision `0003_profiles_pauses` (`down_revision` = 0002), including `uq_pauses_user_id_active` and the plain `user_id` index.

**Tests:** every named CHECK on both tables; defaults (`day_windows`, `fallback_minutes`, `weekly_change_rule`); a second active pause for the same user is rejected, a second cleared pause is allowed; cascade from users; `alembic check` still clean.

## S3: planned_actions, checkins and decisions (revision 0004)

**Spec 001 sections:** tables `planned_actions`, `checkins`, `decisions`, Decisions OQ-2.

**In scope:** three model modules; revision `0004_plans_checkins_decisions` (`down_revision` = 0003) with all indexes.

**Tests:** every named CHECK on the three tables; UNIQUE (`user_id`, `plan_version`, `local_date`); `status` default; the full test 7 (raw-SQL user delete removes rows from all six other tables); test 8 (both SET NULL cases); full round trip to base and back and `alembic check` over all three revisions.

**Done when:** every item in spec 001 "Acceptance criteria" is ticked.

## S4: Error shape, CSRF, settings, sessions, /api/me, logout

**Spec 002 sections:** Conventions, Error shape, Part 1 "Sessions", `/api/me` and logout (Flow steps 4-5), Code layout (backend parts).

**In scope**
- `app/api/errors.py`: the error shape, the replacement 422 handler (`loc` and `msg` only), the CSRF check.
- Settings: all six new variables from "Library and settings", with startup failing if `SESSION_SECRET` is shorter than 32 bytes; `.env.example` placeholders.
- `app/tools/auth.py`: `create_session`, `get_user_for_session` (rolling expiry), `delete_session`, `is_user_paused`.
- `current_user` dependency, `GET /api/me`, `POST /api/auth/logout`, `app/schemas/auth.py`.

**Out of scope:** Google, the allowlist, `SessionMiddleware`, any frontend change.

**Tests (Part 1 list):** 10, 11, 12, 13, 14, 15. Tests create users directly and call `create_session`.

## S5: Google login, callback and allowlist

**Spec 002 sections:** Part 1 Flow steps 1-3 and 6, Callback failures, Allowlist, Library and settings, Decisions OQ-1 and OQ-2.

**Before starting:** Google Cloud setup and `.env` values from `docs/week1-guide.md`.

**In scope:** add `authlib` and `itsdangerous`, move `httpx` to the main dependencies; `SessionMiddleware` configured exactly as specified; login and callback routes; `is_email_allowed`, `get_or_create_user_from_google`.

**Tests (Part 1 list, Google mocked):** 1 to 9.

**Done when (manual):** you can sign in locally and see yourself at http://localhost:5173/api/me; with your email removed from `ALLOWED_EMAILS` you are sent to `/not-invited` (that page appears in S6; until then, check the redirect URL).

## S6: Fetch wrapper, sign-in and not-invited screens

**Spec 002 sections:** Part 1 Code layout (frontend), Callback failures (messages per code).

**In scope**
- `src/api/client.ts` as specified; move the health call onto it.
- `src/pages/SignIn.tsx` with a message per `?error=` code, `src/pages/NotInvited.tsx`.
- A minimal guard: signed-out users go to `/sign-in`; signed-in users see a temporary page with their email and a sign-out button. This replaces the Week 0 health page at `/`.

**Out of scope:** step routing (S11).

**Tests:** frontend test 5 (the header); signed-out users reach `/sign-in`; each `error` code shows its message.

## S7: Plan template, tests first

**Spec 002 sections:** Step 4 "Pure functions", "Rules, in order", range examples; Tests "Plan template".

**In scope:** `app/schemas/onboarding.py` with only `ProfileInput`, `TimeWindow` and `PlannedActionDraft`; `app/policy/plan_template.py` with `first_plan_range` and `build_first_plan`.

**How:** ask for the six hand-written cases and the Hypothesis properties first, check the expected plans by hand (especially cases 1, 2 and 6), then implement.

## S8: Step gating, consent, readiness and clear

**Spec 002 sections:** Steps and routing (including the exceptions), Step 1, Step 2, Decisions OQ-1 of spec 001 (one active pause).

**In scope:** a reusable step-gating helper; `CONSENT_VERSION`, `get_consent_text`, `record_consent`, `submit_readiness`, `clear_readiness_pause`; their routes and schemas; row locking per the Transactions convention.

**Before starting:** `docs/content/consent-2026-12-v1.md` must exist (you provide it).

**Tests (Onboarding API list):** 1 (for these endpoints), 2, 3, 4.

**Carry-over from S4:** when a request refreshes a session and then returns an error (for example a 409), the refreshed cookie must still be sent. Set it on every response for that request, error responses included, and add a test.

**Carry-over from S5:** `create_session` commits inside itself, so `complete_google_sign_in` is only atomic because the session is created last (tests guard this). Before S8 adds more multi-step tools, move to one rule: only the outermost tool function a route calls commits; helpers such as `create_session` flush but never commit. Keep the S5 atomicity tests passing.

## S9: Profile endpoint and validation

**Spec 002 sections:** Step 3 (body, field rules, built-in activities, custom labels, save behaviour), Decisions OQ-3 and OQ-4.

**In scope:** the profile request model in `app/schemas/onboarding.py`; `save_profile`; `PUT /api/onboarding/profile`.

**Tests (Onboarding API list):** 5 and 6.

## S10: Plan preview, confirm and current plan

**Spec 002 sections:** Step 4 "Today's date", "Preview", "Confirm", "Current plan", Decisions OQ-5.

**In scope:** `preview_first_plan`, `confirm_first_plan`, `get_current_plan`; `app/schemas/plan.py`; the three routes.

**Tests (Onboarding API list):** 7 to 11.

## S11: Step guard, consent and readiness screens

**Spec 002 sections:** Steps and routing, Step 1 and Step 2 screen text, Code layout (frontend).

**In scope:** `src/routes/StepGuard.tsx` (replacing S6's minimal guard), `src/pages/Consent.tsx` (text from `GET /api/onboarding/consent`), `src/pages/Readiness.tsx` (questions, paused message, clear checkbox). Temporary placeholder pages for the `profile`, `plan` and `complete` steps.

**Tests (Frontend list):** 1 and 2.

## S12: Profile screen

**Spec 002 sections:** Step 3.

**In scope:** `src/pages/Profile.tsx` with every field, presets, browser time-zone prefill, quiet-hours defaults, custom activity input, and errors shown from `loc`.

**Tests (Frontend list):** 3.

## S13: Plan preview screen and home placeholder

**Spec 002 sections:** Step 4 "Preview" (editing rules) and "Confirm", Step 2 "Clearing on screen", the `complete` row of the steps table.

**In scope:** `src/pages/PlanPreview.tsx` (edit date, activity, minutes and window; remove a session; confirm; handle `plan_stale`) and `src/pages/Home.tsx` (confirmed plan, plus the clear checkbox while a readiness pause is active).

**Tests (Frontend list):** 4.

**Done when:** every item in spec 002 "Session D acceptance" is ticked. This completes Week 1.
