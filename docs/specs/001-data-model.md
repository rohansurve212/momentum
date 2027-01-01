# Spec 001: Data model and first migration
 
Status: ready for implementation (v3: three migrations, repo paths)
Week: 1, slices S1-S3 (one pull request each; see `docs/specs/week1-slices.md`)
Related: design doc (data model), spec 002 (onboarding, auth and the tool layer)
 
## Goal
 
Create the database schema that every later week builds on, in three Alembic migrations (one per slice), with consistent naming, keys, constraints and time handling. The only rules in this spec are database constraints; all application-level validation belongs to spec 002.
 
## Non-goals
 
Do not build any of the following, even where a column hints at it:
 
- API routes, tools, Pydantic request/validation schemas or UI (spec 002).
- Tables beyond the seven below. Outbox, decision points and proposals come in Weeks 3 and 7.
- Jobs or background tasks: marking days `unknown`, purging `checkins.raw_text` after 90 days (Week 5), and cleaning up expired sessions.
- The mapping from `checkins.response` to `planned_actions.status` (Week 2 spec).
- Seed data.
 
## Conventions (apply to every table unless an exception is labelled)
 
| Rule | Detail |
| --- | --- |
| Table names | Plural snake_case: `users`, `planned_actions` |
| Primary keys | `id uuid`, generated in Python with `uuid.uuid4()` as the ORM default. No server default, so raw-SQL inserts in tests must supply `id`. **Exception:** `profiles` uses `user_id` as its PK (one row per user) |
| Timestamps | `timestamptz`, always UTC. `created_at` on every table |
| Mutable vs append-only | **Mutable** tables have `updated_at`: `users`, `profiles`, `planned_actions`, `pauses`. **Append-only** tables are never updated after insert and have no `updated_at`: `checkins`, `decisions`. The app never updates them; the one exception is the database's own `ON DELETE SET NULL` on their foreign keys. **Exception:** `sessions` is updated only through `last_seen_at`, which takes the place of `updated_at` |
| Timestamp defaults | `created_at` and `updated_at`: `server_default=func.now()`. `updated_at` also gets ORM `onupdate=func.now()`. Core or bulk `UPDATE` statements must set `updated_at` explicitly (ORM `onupdate` does not fire for them) |
| Local dates and times | `date` and `time` columns hold the user's local values. Converting between them and UTC (with `zoneinfo` and `users.timezone`) is app logic, not part of this spec |
| Closed sets | `text` with a named `CHECK ... IN (...)`. No Postgres enum types. All values are lowercase snake_case |
| Open sets | `text` with no CHECK, marked "open set" in the table so it isn't mistaken for an omission |
| Lists and maps | `jsonb`. The DB checks only the JSON type and, for lists, the length. The full shape is validated by Pydantic in spec 002 |
| Foreign keys to `users.id` | `ON DELETE CASCADE` at the database level, so deleting a user deletes all their data. ORM relationships, if defined, use `passive_deletes=True` |
| Other foreign keys | `ON DELETE SET NULL`, stated on each column |
| FK indexes | Every FK column is indexed, either alone or as the leading column of a composite index (Postgres does not index FKs automatically) |
| Constraint names | Deterministic, through the SQLAlchemy naming convention below. Every CHECK has the name given in this spec |
| "Missing data" | Business meaning, recorded here for context: a day with no response becomes `unknown` (set by a later job), never `skipped`. `skipped` means the user explicitly skipped |
 
### Naming convention
 
Defined once in `backend/app/models/base.py` and used by both the models and Alembic's `target_metadata`:
 
```python
NAMING_CONVENTION = {
    "pk": "pk_%(table_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "uq": "uq_%(table_name)s_%(column_0_N_name)s",
    "ix": "ix_%(table_name)s_%(column_0_N_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
}
```
 
CHECK names in this spec are the `constraint_name` part. For example, `onboarding_step` becomes `ck_users_onboarding_step`.
 
## Where the code lives
 
- `backend/app/models/base.py`: `Base` (with `MetaData(naming_convention=NAMING_CONVENTION)`) and a timestamp mixin.
- `backend/app/models/<table>.py`: one module per table, re-exported from `backend/app/models/__init__.py`.
- `backend/migrations/env.py`: `target_metadata = Base.metadata` (if not already set).
- Three revisions in `backend/migrations/versions/`, each created in its own slice:
  - `0002_users_sessions.py` (S1): `users`, `sessions`. `down_revision` = `0001_initial` (the revision id in `0001_initial_empty_revision.py`)
  - `0003_profiles_pauses.py` (S2): `profiles`, `pauses`. `down_revision` = `0002_users_sessions`
  - `0004_plans_checkins_decisions.py` (S3): `planned_actions`, `checkins`, `decisions`. `down_revision` = `0003_profiles_pauses`
- `backend/pyproject.toml`, `[tool.importlinter]` section: add `app.models` to the forbidden modules of the "Data access only through tools" contract for `app.api`, `app.agent`, `app.llm` and `app.mcp_server`. `app.tools` stays allowed to import `app.models`. Keep the contract's existing source modules; if the module names differ from these, use the existing ones and mention it in the summary.
 
## Tables
 
The Constraints column lists **database** constraints only. Rules the database cannot reasonably enforce are listed under "App-level rules (spec 002)" below each table. Do not implement them in this spec.
 
### users (mutable)
 
| Column | Type | Null | Default | Constraints / notes |
| --- | --- | --- | --- | --- |
| id | uuid | no | Python `uuid4` | PK |
| google_sub | text | no | | UNIQUE. Google's stable account id; never changes even if the email does |
| email | text | no | | UNIQUE. CHECK `email_lowercase`: `email = lower(email)` |
| display_name | text | yes | | From Google; used only for a greeting |
| timezone | text | yes | | NULL until onboarding. IANA name such as `America/Toronto` |
| quiet_hours_start | time | yes | | NULL until onboarding |
| quiet_hours_end | time | yes | | NULL until onboarding. May be earlier than start (the window crosses midnight) |
| consent_version | text | yes | | NULL until consent |
| consent_at | timestamptz | yes | | NULL until consent |
| onboarding_step | text | no | `'consent'` | CHECK `onboarding_step`: in (`consent`, `readiness`, `profile`, `plan`, `complete`) |
| created_at | timestamptz | no | `now()` | |
| updated_at | timestamptz | no | `now()` | ORM `onupdate` |
 
Additional CHECKs:
 
- `quiet_hours_paired`: `(quiet_hours_start IS NULL) = (quiet_hours_end IS NULL)`
- `consent_paired`: `(consent_version IS NULL) = (consent_at IS NULL)`
 
App-level rules (spec 002): lowercase email before saving; `timezone` must load with `zoneinfo.ZoneInfo`.
 
### sessions (exception: updated only through `last_seen_at`)
 
| Column | Type | Null | Default | Constraints / notes |
| --- | --- | --- | --- | --- |
| id | uuid | no | Python `uuid4` | PK |
| user_id | uuid | no | | FK `users.id` ON DELETE CASCADE. Indexed |
| token_hash | text | no | | UNIQUE. Lowercase hex SHA-256 of the session token; the raw token exists only in the cookie. CHECK `token_hash_format`: `token_hash ~ '^[0-9a-f]{64}$'` |
| created_at | timestamptz | no | `now()` | |
| expires_at | timestamptz | no | | CHECK `expires_after_created`: `expires_at > created_at` |
| last_seen_at | timestamptz | no | `now()` | |
 
### profiles (mutable; exception: PK is `user_id`)
 
| Column | Type | Null | Default | Constraints / notes |
| --- | --- | --- | --- | --- |
| user_id | uuid | no | | PK and FK `users.id` ON DELETE CASCADE |
| goal | text | yes | | CHECK `goal`: in (`routine`, `energy`, `active_ageing`, `keep_up_family`, `less_stress`) |
| activities | jsonb | no | | CHECK `activities_array`: `CASE WHEN jsonb_typeof(activities) = 'array' THEN jsonb_array_length(activities) BETWEEN 1 AND 8 ELSE false END` (CASE guarantees the length is only taken for arrays) |
| preferred_days | jsonb | no | | CHECK `preferred_days_array`: `CASE WHEN jsonb_typeof(preferred_days) = 'array' THEN jsonb_array_length(preferred_days) BETWEEN 1 AND 7 ELSE false END` (CASE guarantees the length is only taken for arrays) |
| default_window_start | time | no | | |
| default_window_end | time | no | | CHECK `default_window_order`: `default_window_end > default_window_start` (windows do not cross midnight) |
| day_windows | jsonb | no | `'{}'::jsonb` | Optional per-day overrides, e.g. `{"5": {"start": "09:00", "end": "11:00"}}`. CHECK `day_windows_object`: `jsonb_typeof(day_windows) = 'object'` |
| realistic_minutes | smallint | no | | CHECK `realistic_minutes`: in (10, 15, 20, 30, 45) |
| fallback_activity | text | no | | Open set |
| fallback_minutes | smallint | no | `10` | CHECK `fallback_minutes`: `BETWEEN 5 AND 30` |
| weekly_change_rule | text | no | `'no_increase_below_60pct'` | CHECK `weekly_change_rule`: in (`no_increase_below_60pct`) |
| created_at | timestamptz | no | `now()` | |
| updated_at | timestamptz | no | `now()` | ORM `onupdate` |
 
App-level rules (spec 002):
 
- `activities` items are activity keys or custom labels (the list is in spec 002).
- `preferred_days` items are unique ints, 0 = Monday ... 6 = Sunday.
- `day_windows` keys are `"0"` to `"6"`, and each value has `start` < `end` as `HH:MM`.
- `fallback_activity` is one of the user's `activities`, or `walking`.
 
### planned_actions (mutable)
 
| Column | Type | Null | Default | Constraints / notes |
| --- | --- | --- | --- | --- |
| id | uuid | no | Python `uuid4` | PK |
| user_id | uuid | no | | FK `users.id` ON DELETE CASCADE |
| plan_version | integer | no | | CHECK `plan_version_positive`: `plan_version >= 1`. Meaning: see OQ-2 |
| local_date | date | no | | User's local date |
| window_start | time | no | | |
| window_end | time | no | | CHECK `window_order`: `window_end > window_start` |
| activity | text | no | | Open set |
| planned_minutes | smallint | no | | CHECK `planned_minutes`: `BETWEEN 5 AND 180` |
| status | text | no | `'planned'` | CHECK `status`: in the values below |
| created_at | timestamptz | no | `now()` | |
| updated_at | timestamptz | no | `now()` | ORM `onupdate` |
 
Status values (meanings are for context; transitions are later specs):
 
| Value | Meaning |
| --- | --- |
| `planned` | Scheduled, no outcome yet |
| `done` | Completed as planned |
| `shortened` | Completed, but shorter than planned |
| `rescheduled` | Moved to another time or day |
| `rest` | User chose a rest day |
| `skipped` | User explicitly skipped |
| `unknown` | No response by the end of the day (set by a later job) |
 
Indexes:
 
- UNIQUE (`user_id`, `plan_version`, `local_date`)
- (`user_id`, `local_date`)
 
### checkins (append-only; written from Week 2)
 
The table is created now and left unused until Week 2.
 
| Column | Type | Null | Default | Constraints / notes |
| --- | --- | --- | --- | --- |
| id | uuid | no | Python `uuid4` | PK |
| user_id | uuid | no | | FK `users.id` ON DELETE CASCADE |
| planned_action_id | uuid | yes | | FK `planned_actions.id` ON DELETE SET NULL. Indexed |
| source | text | no | | CHECK `source`: in (`button`, `email_link`, `push_link`, `text`, `mcp`) |
| response | text | yes | | CHECK `response`: in (`done`, `shorter`, `later`, `rest`, `not_now`) |
| actual_minutes | smallint | yes | | CHECK `actual_minutes`: `BETWEEN 0 AND 300` |
| raw_text | text | yes | | User-written free text from Week 5. May contain anything the user types; purged after 90 days by a Week 5 job (not this spec) |
| created_at | timestamptz | no | `now()` | |
 
Indexes:
 
- (`user_id`, `created_at`)
- (`planned_action_id`)
 
### decisions (append-only; written from Week 2)
 
The table is created now and left unused until Week 2.
 
| Column | Type | Null | Default | Constraints / notes |
| --- | --- | --- | --- | --- |
| id | uuid | no | Python `uuid4` | PK |
| user_id | uuid | no | | FK `users.id` ON DELETE CASCADE |
| trigger_type | text | no | | CHECK `trigger_type`: in (`checkin`, `scheduled_point`, `today_view`) (`today_view` added by revision 0005, spec 003) |
| checkin_id | uuid | yes | | FK `checkins.id` ON DELETE SET NULL. Indexed |
| planned_action_id | uuid | yes | | FK `planned_actions.id` ON DELETE SET NULL. Indexed |
| action | text | no | | CHECK `action`: in (`pause`, `no_action`, `offer_shorter`, `offer_reschedule`, `offer_restart`, `remind_plan`) |
| reason_code | text | no | | Open set (codes are defined by the policy, Week 2) |
| policy_version | text | no | | |
| inputs_hash | text | no | | |
| created_at | timestamptz | no | `now()` | |
 
Indexes:
 
- (`user_id`, `created_at`)
- (`checkin_id`)
- (`planned_action_id`)
 
### pauses (mutable: only `cleared_at` changes after insert)
 
| Column | Type | Null | Default | Constraints / notes |
| --- | --- | --- | --- | --- |
| id | uuid | no | Python `uuid4` | PK |
| user_id | uuid | no | | FK `users.id` ON DELETE CASCADE |
| reason | text | no | | CHECK `reason`: in (`readiness`, `safety_flag`, `travel`, `user_choice`) |
| started_at | timestamptz | no | `now()` | |
| cleared_at | timestamptz | yes | | NULL means the pause is active. CHECK `cleared_after_started`: `cleared_at IS NULL OR cleared_at >= started_at` |
| created_at | timestamptz | no | `now()` | |
| updated_at | timestamptz | no | `now()` | ORM `onupdate` |
 
Indexes:
 
- UNIQUE partial index on (`user_id`) WHERE `cleared_at IS NULL`, named `uq_pauses_user_id_active`. At most one active pause per user; it also serves the "is this user paused?" lookup (see OQ-1).
- (`user_id`), so the FK is indexed for cascades and pause history.
 
Privacy: readiness answers are never stored. Only the existence and reason of a pause are recorded. No column in this schema is designed to hold health details. The exception is `checkins.raw_text`, which holds whatever the user writes and is purged after 90 days.
 
## Migration rules
 
- Never edit a migration after it is committed; add a new one.
- Autogenerate may be used as a starting point, but the revision must be reviewed by hand. All constraint and index names must match this spec, and `server_default`, partial indexes and CHECKs must be present (autogenerate misses some of these).
- Each revision's `downgrade()` drops only its own tables, in reverse dependency order: 0004 drops `decisions`, `checkins`, `planned_actions`; 0003 drops `pauses`, `profiles`; 0002 drops `sessions`, `users`.
- `alembic upgrade head` and `alembic downgrade base` must both work on an empty database.
- The test suite's session fixture applies migrations to `momentum_test` (already in place from Week 0).
 
## Tests required
 
Integration tests against `momentum_test`, in `backend/tests/integration/test_schema.py` (split into several files if it gets long):
 
1. **Migration round trip:** upgrade → downgrade to base → upgrade succeeds.
2. **No model drift:** `alembic check` reports no differences between the models and the migrated database.
3. **CHECK constraints:** each named CHECK rejects one bad value. Parametrize per table over constraint names. Assert on the constraint name in the error, not just that an error was raised.
4. **Paired columns:** `quiet_hours_paired` and `consent_paired` reject one-set-one-null and accept both-null and both-set.
5. **UNIQUE constraints reject duplicates:** `users.email`, `users.google_sub`, `sessions.token_hash`, (`user_id`, `plan_version`, `local_date`), and a second active pause for the same user (a second *cleared* pause is allowed).
6. **Defaults:** a minimal insert gets `users.onboarding_step = 'consent'`, `profiles.day_windows = {}`, `profiles.fallback_minutes = 10`, `profiles.weekly_change_rule = 'no_increase_below_60pct'`, `planned_actions.status = 'planned'`, and non-null `created_at` and `updated_at`.
7. **Cascade:** deleting a user **with raw SQL** (to prove DB-level behaviour, not ORM behaviour) removes their rows from all six other tables.
8. **SET NULL:**
   - Deleting a planned action sets `checkins.planned_action_id` and `decisions.planned_action_id` to NULL.
   - Deleting a check-in sets `decisions.checkin_id` to NULL.
9. **Timestamps:** values read back through the ORM are timezone-aware and in UTC.
10. **Import boundary:** `make lint` (import-linter) fails if a module in `app.api` imports `app.models`. Verify it once by hand; no permanent test is needed.
 
## Acceptance criteria
 
- [ ] All seven tables exist with the columns, defaults, constraints (with the names above) and indexes in this spec
- [ ] Models live in `backend/app/models/`, one module per table, using the shared naming convention
- [ ] Import-linter forbids `app.models` for `app.api`, `app.agent`, `app.llm` and `app.mcp_server`; `app.tools` is still allowed
- [ ] `alembic upgrade head && alembic downgrade base && alembic upgrade head` succeeds on an empty database
- [ ] `alembic check` reports no drift
- [ ] `make lint` and `make test` are green
 
## Boundaries
 
- You may create or modify only these files:
  - `backend/app/models/**`
  - `backend/migrations/env.py`
  - `backend/migrations/versions/0002_users_sessions.py`, `0003_profiles_pauses.py`, `0004_plans_checkins_decisions.py` (each only in its own slice)
  - `backend/tests/integration/test_schema*.py`
  - the `[tool.importlinter]` section of `backend/pyproject.toml`
- Do not add or upgrade dependencies. Do not modify the initial revision.
- Do not implement anything from the Non-goals or any "App-level rules (spec 002)" list.
- If anything in this spec is ambiguous or contradictory, or the repository doesn't match it (module names, existing fixtures), stop and list the questions instead of choosing.
 
## Working approach
 
1. Read `CLAUDE.md` and this spec. Post a short plan (files and order) before writing code.
2. Build in this order: `base.py` with the naming convention → one model per table → the slice's migration (review it against this spec line by line) → tests → the import-linter contract.
3. Run `make lint`, `make test`, the migration round trip and `alembic check`. Repeat until all are green.
4. Finish with a summary: files changed, any deviation from this spec and why, and anything you think the spec got wrong.
 
## Decisions (resolved open questions)
 
| ID | Question | Decision |
| --- | --- | --- |
| OQ-1 | Can a user have more than one active pause at a time? | No. At most one active pause per user, enforced by the unique partial index `uq_pauses_user_id_active`. If a second reason comes up while paused, the existing pause stands |
| OQ-2 | What does `plan_version` mean, and which version is current? | Each re-plan writes a full set of rows for the remaining days under a new version. The current plan is the highest `plan_version` for the user. To be recorded in the design doc |
| OQ-3 | Should `activity` and `fallback_activity` have a length limit at the DB level? | No. Spec 002 validates labels |
