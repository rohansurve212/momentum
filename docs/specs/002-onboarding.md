# Spec 002: Google sign-in and onboarding
 
Status: ready for implementation (v3: aligned with slices and repo)
Week: 1, slices S4-S13 (one pull request per slice; see `docs/specs/week1-slices.md`). The Session B, C and D groupings below describe the overall shape; the slices define each pull request
Related: spec 001 v3 (data model), decision 003 (Google sign-in)
 
## Goal
 
A person on the allowlist signs in with Google, gives consent, answers the readiness check, fills in their profile and confirms a week 1 plan. A "yes" on the readiness check creates a pause. Everything runs locally; deployment is Week 3.
 
This spec also owns the **app-level rules** that spec 001 leaves out of the database: lowercase email, valid time zone, activity list contents, `preferred_days` values, `day_windows` shape, and `fallback_activity` membership.
 
## Non-goals
 
- No today view, check-ins or policy decisions (Week 2). The pause is recorded here, but nothing reads it to block suggestions until Week 2.
- No email sending (Week 3), no magic link, no Apple sign-in.
- No editing the profile or plan after onboarding, and no going back to an earlier step (a settings page comes later).
- **No schema changes.** Spec 001 v3 defines every table and column this spec uses. If you think a migration is needed, stop and ask.
- No re-planning: only `plan_version = 1` is written in this spec.
 
## Conventions (apply to every part)
 
| Rule | Detail |
| --- | --- |
| Layering | Routes (`app/api/`) are thin: parse the request, call one tool, shape the response. All data access goes through `app/tools/`. Routes never import `app.db` or `app.models` (import-linter enforces this) |
| Pydantic schemas | Request and response models, and the domain types used by the plan template, live in `app/schemas/`. That package imports only Pydantic and the standard library: never `app.db`, `app.models` or `app.tools` |
| Transactions | Each tool call that writes runs in one transaction. A step's data and its `onboarding_step` change are saved together or not at all. Onboarding tools lock the user row (`SELECT ... FOR UPDATE`) so a double-click cannot apply a step twice |
| `updated_at` | Tools that update rows through the ORM rely on `onupdate`. Any Core `UPDATE` must set `updated_at` explicitly (spec 001 v3) |
| Wire formats | Dates are ISO `YYYY-MM-DD`. Times are `HH:MM` (24-hour, zero-padded). Weekdays are ints, 0 = Monday ... 6 = Sunday. Time zones are IANA names |
| Closed-set values | Exactly the lowercase values from spec 001 v3 |
| Errors | Every error response uses the shape below, including unknown URLs (404) and wrong methods (405). The one exception is `GET /api/health`, a monitoring endpoint that keeps its Week 0 shape |
| Logging | Log user ids, never emails, tokens, readiness answers or request bodies. No request-body logging middleware on any route |
 
### Error shape
 
```json
{"error": {"code": "wrong_step", "message": "Human-readable text", "current_step": "profile"}}
```
 
`message` is for developers; the frontend shows its own text per `code`. Extra keys are allowed per code (only `current_step` and `fields` are defined).
 
Validation errors (422) add `fields`, one entry per problem:
 
```json
{"error": {"code": "validation_error", "message": "Invalid input",
           "fields": [{"loc": ["body", "activities"], "msg": "Choose between 1 and 8 activities"}]}}
```
 
Replace FastAPI's default 422 handler so responses contain only `loc` and `msg`. Never include the submitted value (FastAPI's default `input` key would echo readiness answers back).
 
| Code | Status | When |
| --- | --- | --- |
| `not_authenticated` | 401 | No cookie, unknown token or expired session |
| `csrf_header_missing` | 403 | A state-changing request without `X-Requested-With: momentum` |
| `wrong_step` | 409 | The endpoint does not match the user's `onboarding_step` (includes `current_step`) |
| `no_active_readiness_pause` | 409 | Clearing when there is no active readiness pause |
| `plan_stale` | 409 | Confirming a plan whose dates are no longer in range (the date changed since preview) |
| `validation_error` | 422 | Any invalid body (includes `fields`) |
| `consent_version_mismatch` | 422 | Consent body has a version other than `CONSENT_VERSION` |
| `not_found` | 404 | Unknown URL under `/api` |
| `method_not_allowed` | 405 | Wrong HTTP method for a known URL |
| `database_unavailable` | 503 | The database can't be reached (any route except `/api/health`, and the Google callback, which redirects with `error=unavailable` instead) |
| `internal_error` | 500 | Any unhandled exception. The response never includes exception details; the server log records the exception and the user id only |
 
---
 
## Part 1: Google sign-in (Session B)
 
### Flow
 
1. The frontend sign-in page has one button, "Continue with Google", which links to `GET /api/auth/google/login`.
2. The backend redirects to Google with `state`, `nonce` and PKCE, requesting only the scopes `openid email profile`. It also sends `prompt=select_account`, so Google always shows the account chooser and someone who isn't invited can pick a different account. The redirect URI sent to Google is always `GOOGLE_REDIRECT_URI` from settings. **Never derive it from the incoming request** (behind the Vite proxy, the request URL has the backend's port).
3. Google redirects back to `GET /api/auth/google/callback`. The backend:
   1. Exchanges the code and validates the ID token (issuer, audience, expiry, nonce) using the library, never by hand.
   2. Rejects the login if `email_verified` is not `true`.
   3. Lowercases the email and checks it against `ALLOWED_EMAILS`. If it is not allowed, redirects to `FRONTEND_URL` + `/not-invited` and creates nothing.
   4. Finds the user by `google_sub`, or creates one (`onboarding_step` takes its default, `consent`). Updates `email` (lowercased) and `display_name` if they changed.
   5. Creates a session (below) and sets the cookie.
   6. Redirects to `FRONTEND_URL` + `/`. The frontend then routes by `onboarding_step`. There is no `next` or return-URL parameter, so the callback cannot be used as an open redirect.
4. `POST /api/auth/logout` deletes the session row and clears the cookie. It returns 204, and also returns 204 with no session.
5. `GET /api/me` returns the signed-in user, or 401 `not_authenticated`:
   ```json
   {"id": "uuid", "email": "a@b.com", "display_name": "Ana", "onboarding_step": "profile", "is_paused": false}
   ```
   `is_paused` is true when the user has an active pause of any reason (`cleared_at IS NULL`).
 
### Callback failures
 
Every failure redirects the browser to `FRONTEND_URL` + `/sign-in?error=<code>`, creates nothing and logs a warning with the code (no email). The sign-in page shows a short message for each code.
 
| Situation | `error` code |
| --- | --- |
| User cancelled at Google (`error=access_denied`) | `cancelled` |
| Missing or invalid `state`, a failed code exchange, or an invalid ID token | `auth_failed` |
| `email_verified` is not true | `email_not_verified` |
| The email (new or updated) already belongs to a different user, i.e. a different `google_sub` | `account_conflict` (see OQ-1) |
| Google can't be reached (a network error or timeout at login or during the code exchange), or the database can't be reached during the callback | `unavailable` |
 
Not invited is the one exception: it redirects to `/not-invited`, as in step 3.3 of the flow.
 
### Allowlist
 
- `ALLOWED_EMAILS` is parsed once at startup: split on commas, trim, lowercase, drop empties. If the list is empty, nobody can sign in.
- The allowlist is checked only at sign-in. Removing someone from it doesn't end their existing sessions (see OQ-2).
 
### Library and settings
 
- Use Authlib's Starlette integration for OAuth/OIDC. Do not hand-write token validation or crypto.
- The OAuth `state`, `nonce` and PKCE verifier live in Starlette's `SessionMiddleware` during the redirect only. Configure it with:
  - `secret_key=SESSION_SECRET`
  - `session_cookie="momentum_oauth"`
  - `max_age=600`
  - `same_site="lax"`
  - `https_only` true when `APP_ENV` is not `development`
- Allowed dependency changes: add `authlib` and `itsdangerous` (needed by `SessionMiddleware`), and move `httpx` from the dev group to the main dependencies (Authlib's HTTP client needs it at runtime). `hypothesis` is already in the dev group. Any other dependency must be justified in the plan and approved before you add it.
- In development, the redirect URI goes through the Vite proxy so the browser sees one origin: `http://localhost:5173/api/auth/google/callback`.
 
New environment variables (placeholders in `.env.example`, real values only in `.env`, loaded through the existing settings class). `APP_ENV` already exists from Week 0.
 
| Variable | Purpose |
| --- | --- |
| `GOOGLE_CLIENT_ID` | From the Google Cloud OAuth client |
| `GOOGLE_CLIENT_SECRET` | From the Google Cloud OAuth client |
| `GOOGLE_REDIRECT_URI` | `http://localhost:5173/api/auth/google/callback` in development |
| `SESSION_SECRET` | Random string of 32+ bytes for the OAuth state cookie. Startup fails if it is shorter |
| `ALLOWED_EMAILS` | Comma-separated list of allowed emails |
| `FRONTEND_URL` | `http://localhost:5173` in development |
 
### Sessions
 
- **Token:** `secrets.token_urlsafe(32)`. Store only `hashlib.sha256(token.encode()).hexdigest()` (lowercase hex, matching spec 001's `token_hash_format` CHECK) in `sessions.token_hash`.
- **Cookie `momentum_session`:** `HttpOnly`, `SameSite=Lax`, `Path=/`, and `Secure` when `APP_ENV` is not `development`. Max age 30 days.
- **Creation:** `created_at = last_seen_at = now`, `expires_at = now + 30 days`.
- **Rolling expiry:** on an authenticated request, if more than 1 day has passed since `last_seen_at`:
  1. Set `last_seen_at = now` and `expires_at = now + 30 days`.
  2. Re-set the cookie with a fresh 30-day max age.
 
  Otherwise, write nothing. This avoids a database write on every request.
- **Expired or unknown token:** delete the row if it is expired, return 401 `not_authenticated`, and clear the cookie.
- **CSRF:** every state-changing request under `/api` (POST, PUT, PATCH, DELETE) requires the header `X-Requested-With: momentum`, checked in one place (middleware or a router-level dependency). Requests without it get 403 `csrf_header_missing`. Together with `SameSite=Lax`, this blocks cross-site form posts. The OAuth GET routes are not affected.
 
### Code layout
 
- `app/tools/auth.py`:
  - `complete_google_sign_in(db, identity) -> SignInResult`: checks `email_verified`, then the allowlist, then finds or creates the user and creates the session, in one transaction. The callback route calls only this tool
  - `is_email_allowed(email)`
  - `get_or_create_user_from_google(sub, email, email_verified, display_name)`
  - `create_session(user_id) -> token`
  - `get_user_for_session(token) -> (user, refreshed) | None`
  - `delete_session(token)`
  - `is_user_paused(user_id)`
- `app/api/auth.py`: the login, callback, logout and `/me` routes, plus a `current_user` dependency that calls `app.tools.auth` and re-sets the cookie when `refreshed` is true.
- `app/api/errors.py`: the error shape, the replacement 422 handler and the CSRF check.
- `app/schemas/auth.py`: the `/me` response model.
- Frontend:
  - `src/api/client.ts`: a fetch wrapper that always sends `X-Requested-With: momentum` and `credentials: "same-origin"`, parses the error shape, and on 401 sends the user to `/sign-in`.
  - `src/pages/SignIn.tsx`: shows a message per `?error=` code.
  - `src/pages/NotInvited.tsx`
  - The Week 0 health page (`src/pages/HomePage.tsx`, its test and `src/api/health.ts`) is removed; the placeholder home is built in Part 2 (`src/pages/Home.tsx`).
 
### Tests (never call Google; mock Authlib's token exchange and ID-token parsing)
 
1. A callback with a valid, allowed, verified identity:
   - creates a user and a session;
   - sets `momentum_session` with the right flags;
   - redirects to `FRONTEND_URL/`.
2. A second login with the same `google_sub` reuses the user and updates a changed email (stored lowercase).
3. An email in mixed case on the allowlist is accepted and stored lowercase.
4. Not on the allowlist: no user and no session created; redirect to `/not-invited`.
5. `email_verified: false` → redirect to `/sign-in?error=email_not_verified`, nothing created.
6. Invalid or missing `state` → redirect to `/sign-in?error=auth_failed`.
7. `error=access_denied` from Google → `/sign-in?error=cancelled`.
8. A new `google_sub` whose email belongs to another user → `/sign-in?error=account_conflict`, nothing created or changed.
9. The redirect URI sent to Google equals `GOOGLE_REDIRECT_URI`.
10. `/api/me` with no cookie, an unknown token or an expired session returns 401 with code `not_authenticated` and clears the cookie. The expired session's row is deleted.
11. Rolling expiry, with time frozen:
    - a request less than 1 day after `last_seen_at` writes nothing;
    - a request more than 1 day after extends `expires_at` and re-sets the cookie.
12. Logout deletes the session; the old cookie then gets 401.
13. A POST without `X-Requested-With: momentum` gets 403 with code `csrf_header_missing`.
14. The raw session token never appears in the database or in captured logs (`caplog`).
15. A 422 response never contains the submitted values.
 
### Session B acceptance
 
- [x] In a desktop browser, you can sign in with Google and land on `/`. `/api/me` returns you.
- [x] An email not on the allowlist reaches `/not-invited` and creates no user.
- [x] Part 1 tests pass; `make lint` and `make test` are green; CI is green on the pull request.
 
---
 
## Part 2: Onboarding (Sessions C and D)
 
### Steps and routing
 
`users.onboarding_step` drives the frontend. After sign-in, the route guard calls `/api/me` and sends the user to the screen for their current step. Each step's endpoint moves the user to the next step only when its input is valid.
 
| Step | Screen | Endpoint(s) | Moves to |
| --- | --- | --- | --- |
| `consent` | Consent | `POST /api/onboarding/consent` | `readiness` |
| `readiness` | Readiness check | `POST /api/onboarding/readiness` | `profile` |
| `profile` | Profile | `PUT /api/onboarding/profile` | `plan` |
| `plan` | Plan preview | `POST /api/onboarding/plan/preview` (no change), then `POST /api/onboarding/plan/confirm` | `complete` |
| `complete` | Placeholder home ("Your plan starts tomorrow") listing the confirmed plan | `GET /api/plan/current` | - |
 
Step gating:
 
- A step endpoint called when `onboarding_step` is not that step returns 409 `wrong_step` with `current_step`. This includes repeating a step that is already done.
- **Exceptions:**
  - `GET /api/onboarding/consent` works at any step.
  - `POST /api/onboarding/readiness/clear` works at `profile`, `plan` and `complete`.
  - `GET /api/plan/current` requires `complete` (otherwise `wrong_step`).
- All onboarding and plan endpoints require a signed-in user (401 otherwise).
 
### Step 1: Consent
 
- The consent text is in `docs/content/consent-2026-12-v1.md`. **You provide this file; the agent must not write or edit it.** If it is missing, stop and ask.
- Its version string `2026-12-v1` is a backend constant, `CONSENT_VERSION`, in `app/tools/onboarding.py`.
- `GET /api/onboarding/consent` → `{"version": "2026-12-v1", "text_markdown": "..."}`. The backend reads the file, so the frontend never bundles it.
- The consent screen renders the Markdown and has one button labelled exactly **I agree** (the text ends with "Select **I agree** to continue"). There is no decline button; a user who doesn't agree simply leaves.
- `POST /api/onboarding/consent`:
  - Body: `{"consent_version": "2026-12-v1"}`. Rejected with 422 `consent_version_mismatch` if it differs from `CONSENT_VERSION`.
  - Saves `consent_version` and `consent_at = now` together (spec 001's `consent_paired` CHECK).
  - Response: `{"onboarding_step": "readiness"}`.
 
### Step 2: Readiness check
 
Note shown above the questions:
 
> These questions help us avoid suggesting activity when it may not be right for you. They aren't a medical assessment, and your answers aren't stored, only whether suggestions are paused.
 
Questions (each Yes / No, all required):
 
1. Has a doctor or other health professional told you to limit or avoid physical activity?
2. Do you get chest pain, feel faint, or get unusually short of breath when you're active?
3. Are you recovering from an injury, surgery or illness that affects how you move?
4. Is there any other reason you're unsure whether it's safe for you to be more active?
 
Behaviour:
 
- **`POST /api/onboarding/readiness`**
  - Body: `{"answers": [false, false, true, false]}`, exactly 4 booleans (anything else is 422).
  - Any `true`: create a `pauses` row with `reason = 'readiness'`, unless the user already has an active pause. Spec 001 allows at most one active pause per user, so the existing one stands and no second row is created.
  - Response: `{"paused": true, "onboarding_step": "profile"}` or `{"paused": false, "onboarding_step": "profile"}`. `paused` reflects whether the user now has an active pause.
- **Paused message on screen:** "Please check with a health professional before becoming more active. You can still set up your profile and plan; Momentum won't suggest any activity until you confirm you're ready."
- **Privacy:** the answers are never stored, logged or echoed in any response, including error responses. Only the existence and reason of a pause are recorded.
- **`POST /api/onboarding/readiness/clear`**
  - Body: `{"confirmed": true}`. `false` or a missing value is 422.
  - Sets `cleared_at = now` on the user's active pause with `reason = 'readiness'`. If there is none, returns 409 `no_active_readiness_pause`. It never clears pauses with other reasons.
  - Response: `{"paused": false}`, or `true` if a pause with another reason is still active.
- **Clearing on screen:** the paused message offers a checkbox, "I've checked with a health professional and I'm ready to be more active." The placeholder home also shows it while a readiness pause is active. Settings come later.
- Paused users continue onboarding normally. The pause only blocks suggestions, which the policy enforces from Week 2.
 
### Step 3: Profile
 
`PUT /api/onboarding/profile`. Validation is done by Pydantic models in `app/schemas/onboarding.py`, used as the route's request body (as in S8), so an invalid body returns 422 before the step check. The frontend validates too, for convenience only. Error messages never include the submitted value. `goal`, `day_windows` and `fallback.minutes` may be omitted (`null`, `{}`, `10`); every other field is required. Weekdays and minutes must be JSON integers, not strings or booleans.
 
Body:
 
```json
{
  "goal": "energy",
  "activities": ["walking", "yoga", "Pickleball"],
  "preferred_days": [0, 2, 4],
  "default_window": {"start": "07:00", "end": "09:00"},
  "day_windows": {"5": {"start": "09:00", "end": "11:00"}},
  "realistic_minutes": 20,
  "fallback": {"activity": "walking", "minutes": 10},
  "timezone": "America/Toronto",
  "quiet_hours": {"start": "21:00", "end": "07:00"}
}
```
 
| Field | Input on screen | Rules (all enforced in the backend) |
| --- | --- | --- |
| `goal` | Single choice, optional | `null` or one of: `routine` "Build a routine I can keep" · `energy` "Have more energy" · `active_ageing` "Stay active as I get older" · `keep_up_family` "Keep up with family" · `less_stress` "Feel less stressed". No free text |
| `activities` | Multi-select plus "Add your own" | 1 to 8 items, unique when compared case-insensitively. Each item is a built-in key or a custom label (rules below). Order is kept; it drives the rotation in Step 4 |
| `preferred_days` | Weekday toggles | 1 to 7 unique ints from 0 to 6 (0 = Monday). Stored sorted ascending |
| `default_window` | Presets plus custom | Morning 07:00–09:00 · Lunch 12:00–13:30 · Evening 18:00–20:00 · custom. `end` must be after `start` (no crossing midnight) |
| `day_windows` | Optional per-day override | Object, may be empty. Keys are `"0"` to `"6"`; each value follows the `default_window` rules. Stored as given |
| `realistic_minutes` | Single choice | "On a busy day, how long can you realistically be active?" One of 10 / 15 / 20 / 30 / 45 |
| `fallback` | Activity and minutes | Label: "Your plan B when time is short". `activity` is one of the submitted `activities` or `walking`; `minutes` is 5–30, default 10 |
| `timezone` | Prefilled from the browser (`Intl.DateTimeFormat().resolvedOptions().timeZone`); the user confirms | Must exactly match a name in `zoneinfo.available_timezones()` (case-sensitive), computed once at startup |
| `quiet_hours` | Two time pickers, default 21:00–07:00 | Valid times; may cross midnight; `start` must not equal `end` (see OQ-4) |
 
Built-in activity keys and their labels:
 
| Key | Label |
| --- | --- |
| `walking` | Walking |
| `cycling` | Cycling |
| `yoga` | Yoga |
| `bodyweight` | Bodyweight exercises |
| `swimming` | Swimming |
| `dancing` | Dancing |
| `gardening` | Gardening |
| `stretching` | Stretching |
 
Custom labels:
 
- Normalise to Unicode NFC, trim, and collapse repeated ordinary spaces. Tabs and newlines are rejected.
- The result must be 2–30 characters. Each character is a letter, a digit, a combining mark (so scripts such as Devanagari and Tamil work; see OQ-3), a space or a hyphen, and at least one character is a letter or digit.
- A label exactly equal to a built-in key (`yoga`) is that built-in. Any other spelling that matches a built-in key or label case-insensitively (`Yoga`, `Bodyweight exercises`) is rejected; the frontend offers the built-in instead.
- It is stored exactly as cleaned.
- `fallback.activity` must exactly match one of the cleaned activities, or be the key `walking`.
 
Save behaviour (one transaction):
 
- Insert the `profiles` row:
  - `fallback_activity` and `fallback_minutes` come from `fallback`.
  - `weekly_change_rule` takes its DB default.
- Update `users.timezone` and `users.quiet_hours_start/end` together (spec 001's `quiet_hours_paired` CHECK).
- Set `onboarding_step = 'plan'`.
- Response: `{"onboarding_step": "plan"}`.
 
### Step 4: Plan template, preview and confirm
 
#### Pure functions
 
Both live in `app/policy/plan_template.py`, so the "Pure policy" import contract covers them. They import only the standard library and `app.schemas`. If that contract forbids `app.schemas`, stop and ask.
 
```python
def first_plan_range(today_local: date, preferred_days: list[int]) -> tuple[date, date]: ...
def build_first_plan(profile: ProfileInput, today_local: date) -> list[PlannedActionDraft]: ...
```
 
`ProfileInput`, `TimeWindow` and `PlannedActionDraft` (`local_date`, `activity`, `planned_minutes`, `window`) are defined in `app/schemas/onboarding.py`.
 
#### Rules, in order
 
1. **Range:** `start = today_local + 1 day`. `end` is the first Sunday on or after `start`. If the range has fewer than 3 days, move `end` 7 days later (to the end of the next full Monday–Sunday week).
2. **Days:** include only the user's preferred days within the range.
3. **Weekly cap:** at most 5 sessions in any calendar Monday–Sunday week (a partial first week has its own cap of 5); keep the earliest days.
4. **Never empty:** if rules 1–3 give no sessions (a short range with no preferred day in it), move `end` 7 days later and apply rules 2–3 again. One extension always suffices, because the range then contains a full week.
5. **Activity:** rotate through the user's activities in the order they listed them, continuing across days and starting with the first. The rotation advances once per planned session, so days that are not preferred or are dropped by the cap don't use up a turn.
6. **Minutes:** exactly `realistic_minutes` for every session. The template never plans more.
7. **Window:** `day_windows[str(local_date.weekday())]` if set, otherwise `default_window`.
8. **Deterministic:** the same input always gives the same output. No randomness and no reads of the current time inside either function. Sessions are returned in ascending date order, whatever order `preferred_days` arrives in.
 
`first_plan_range` applies rules 1 and 4 and returns the final range. `build_first_plan` uses it.
 
Range examples (before rule 4):
 
| `today_local` | Range | Days |
| --- | --- | --- |
| Sunday | Mon – Sun | 7 |
| Monday | Tue – Sun | 6 |
| Thursday | Fri – Sun | 3 |
| Friday | Sat – next Sun | 9 |
| Saturday | Sun – next Sun | 8 |
 
#### Today's date
 
The tool computes `today_local = datetime.now(ZoneInfo(user.timezone)).date()` and passes it in. The time zone was saved in Step 3.
 
#### Preview
 
`POST /api/onboarding/plan/preview` (no body). It returns the drafts without saving anything:
 
```json
{"range": {"start": "2026-12-22", "end": "2026-12-27"},
 "activities": ["walking", "yoga", "Pickleball"],
 "sessions": [{"local_date": "2026-12-22", "activity": "walking", "planned_minutes": 20,
               "window": {"start": "07:00", "end": "09:00"}}]}
```
 
`activities` is the user's full activity list, in their order, so the screen can offer every activity, not only the scheduled ones.

On the preview screen, the user can change any session's:
 
- date (any date within the range, not limited to preferred days);
- activity (from their list);
- minutes (5–180);
- window.
 
They can also remove a session. They cannot add sessions. The user's edits win, including minutes above `realistic_minutes`.
 
#### Confirm
 
`POST /api/onboarding/plan/confirm` with `{"sessions": [...]}`, in the same session shape as the preview.
 
The backend recomputes the range for the current `today_local` and validates every item again:
 
- at least 1 session;
- each `local_date` within the range;
- no two sessions on the same date (spec 001's UNIQUE on `user_id`, `plan_version`, `local_date`);
- at most 5 sessions in any Monday–Sunday week;
- `activity` in the user's `activities`;
- `planned_minutes` from 5 to 180;
- window `end` after `start`.
 
Errors:
 
- Any session dated before the recomputed range start returns 409 `plan_stale` (the day changed since preview). The frontend then fetches a new preview.
- Any other failure returns 422 `validation_error`, with `loc` pointing at the session index and field, e.g. `["body", "sessions", 2, "local_date"]`.
 
On success, in one transaction:
 
1. Insert the sessions as `planned_actions` with `plan_version = 1` and `status = 'planned'`.
2. Set `onboarding_step = 'complete'`.
3. Return the plan in the shape below.
 
#### Current plan
 
`GET /api/plan/current` returns the rows with the user's highest `plan_version` (spec 001, OQ-2), ordered by `local_date`:
 
```json
{"plan_version": 1,
 "sessions": [{"id": "uuid", "local_date": "2026-12-22", "activity": "walking", "planned_minutes": 20,
               "window": {"start": "07:00", "end": "09:00"}, "status": "planned"}]}
```
 
### Code layout
 
- `app/tools/onboarding.py`:
  - `CONSENT_VERSION`
  - `get_consent_text`
  - `record_consent`
  - `submit_readiness`
  - `clear_readiness_pause`
  - `save_profile`
  - `preview_first_plan`
  - `confirm_first_plan`
  - `get_current_plan`
- `app/policy/plan_template.py`: `first_plan_range`, `build_first_plan` (pure).
- `app/schemas/onboarding.py` and `app/schemas/plan.py`: request, response and domain models.
- `app/api/onboarding.py` and `app/api/plan.py`: thin routes calling the tools.
- Frontend:
  - `src/pages/Consent.tsx`
  - `src/pages/Readiness.tsx`
  - `src/pages/Profile.tsx`
  - `src/pages/PlanPreview.tsx`
  - `src/pages/Home.tsx` (placeholder)
  - `src/routes/StepGuard.tsx`: sends the user to the screen for their current step and sends signed-out users to `/sign-in`. `/sign-in` and `/not-invited` are public.
 
### Tests
 
#### Plan template (Session C; write these first, before the implementation)
 
Hand-written cases with expected plans:
 
1. Today is a Saturday (range extends a week).
2. All 7 days preferred (capped at 5 per week).
3. One activity only.
4. A day override window.
5. A single preferred day.
6. Today is a Thursday and the only preferred day is Monday (rule 4: a short range with no session extends).
 
Hypothesis properties, over valid profiles and any `today_local`:
 
- the plan is never empty;
- every session's minutes equal `realistic_minutes`;
- every activity is in the user's list;
- every date is within `first_plan_range` and on a preferred day;
- dates are unique;
- there are at most 5 sessions per Monday–Sunday week;
- the same input gives the same output.
 
#### Onboarding API
 
1. Steps called out of order, and a repeated step, return 409 `wrong_step` with `current_step`.
2. Consent:
   - a wrong version returns 422 `consent_version_mismatch`;
   - a correct version saves both consent columns and moves to `readiness`.
3. Readiness:
   - any `true` creates exactly one active readiness pause;
   - all `false` creates none;
   - submitting when a pause is already active creates no second row;
   - the answers are not in the database, the logs or any response;
   - a body with 3 or 5 answers returns 422.
4. Clearing:
   - clearing sets `cleared_at`;
   - `confirmed: false` returns 422;
   - clearing with no active readiness pause returns 409 `no_active_readiness_pause`;
   - a pause with another reason is never cleared.
5. Each of these profile bodies is rejected with 422, with a `loc` naming the field:
   - zero activities;
   - 9 activities;
   - duplicate activities in different case;
   - an invalid custom label;
   - a custom label equal to a built-in;
   - `preferred_days` with a duplicate or a 7;
   - a `day_windows` key `"7"`;
   - a window with end before start;
   - a fallback activity not in the list (and not `walking`);
   - an invalid time zone;
   - quiet hours with start equal to end.
6. A valid profile saves the profile row and the user's time zone and quiet hours, and moves to `plan`.
7. Preview returns the template output and saves nothing.
8. Each of these confirm bodies is rejected with 422:
   - an empty list;
   - duplicate dates;
   - a date outside the range;
   - an activity not in the list;
   - minutes outside 5–180;
   - more than 5 sessions in one week.
9. Confirm with a date before today+1 (simulate with frozen time) returns 409 `plan_stale`.
10. Confirm saves exactly the submitted sessions with `plan_version = 1` and `status = 'planned'`, and moves the user to `complete`. A second confirm returns 409 `wrong_step`.
11. `GET /api/plan/current` returns the confirmed sessions in date order, and returns 409 before `complete`.
 
#### Frontend (Vitest)
 
1. The route guard sends a user to the screen matching `onboarding_step`, and sends a signed-out user to `/sign-in`.
2. The readiness screen shows the paused message and the clear checkbox when the API returns `paused: true`.
3. The profile form shows backend `validation_error` messages next to the right fields, using `loc`.
4. The plan preview handles `plan_stale` by fetching a new preview and telling the user.
5. The fetch wrapper sends `X-Requested-With: momentum` on every request.
 
### Session C acceptance (plan template, consent, readiness, profile: backend only)
 
- [x] Plan template tests (hand-written and Hypothesis) and the API tests for consent, readiness and profile pass.
- [x] `make lint` and `make test` are green; CI is green on the pull request.
 
### Session D acceptance (preview, confirm, current plan, all onboarding screens)
 
- [x] In a desktop browser, you can sign in with Google, finish onboarding and see your confirmed plan. The screens also work in the browser's phone-size device view. (Testing on a real phone waits for the Week 3 deployment, because Google accepts plain-http redirect URIs only on localhost.)
- [x] A "yes" on the readiness check creates a pause, and the confirm checkbox clears it.
- [x] All tests in this spec pass; `make lint` and `make test` are green; CI is green on the pull request.
 
---
 
## Boundaries
 
- You may create or modify only these files:
  - `backend/app/api/**`, `backend/app/tools/**`, `backend/app/schemas/**`, `backend/app/policy/plan_template.py`
  - `backend/app/main.py` (middleware, routers, error handlers)
  - the existing settings module
  - `backend/tests/**`
  - `backend/pyproject.toml` (allowed dependencies only)
  - `.env.example`
  - `frontend/src/**`
  - the frontend test setup
- Do not modify `backend/app/models/**`, any Alembic revision in `backend/migrations/versions/`, the `[tool.importlinter]` contracts in `backend/pyproject.toml`, or `docs/content/**`.
- Do not add dependencies beyond those listed under "Library and settings" without approval.
- Never commit real secrets. `.env` stays untracked.
- If anything in this spec is ambiguous or contradictory, or the repository doesn't match it (module names, settings class, existing contracts), stop and list the questions instead of choosing.
 
## Working approach
 
1. At the start of each slice, read `CLAUDE.md`, the slice in `docs/specs/week1-slices.md`, spec 001 v3 and the sections of this spec it lists. Post a short plan (files and order) for that slice before writing code.
2. Session B: error shape and CSRF → settings → auth tools → routes → tests → sign-in pages.
3. Session C: plan template tests → plan template → consent, readiness and profile tools and routes → tests.
4. Session D: preview, confirm and current plan → frontend pages and guard → frontend tests → manual run-through against the Session D acceptance list.
5. Before finishing each session, run `make lint` and `make test` until both are green.
6. End each session with a summary: files changed, any deviation from this spec and why, and anything you think the spec got wrong.
 
## Decisions (resolved open questions)
 
| ID | Question | Decision |
| --- | --- | --- |
| OQ-1 | What happens if a Google account with a new `google_sub` has an email that another user already has (e.g. a deleted and recreated Google account)? | Reject with `account_conflict`; create and change nothing; resolve by hand |
| OQ-2 | Should removing someone from `ALLOWED_EMAILS` end their existing sessions? | No. The allowlist is checked at sign-in only; to remove someone immediately, delete their `sessions` rows by hand |
| OQ-3 | May custom activity labels contain accented and non-Latin letters? | Yes. Labels are normalised to NFC and may contain letters, digits and combining marks (plain `str.isalnum()` would reject combining marks, e.g. in Devanagari or Tamil). Known limitation: zero-width joiners (needed in some Persian and Sinhala words) are rejected; allow them if a real user needs it |
| OQ-4 | May quiet hours start and end at the same time? | No. Equal times are ambiguous (no quiet hours, or all day), so they are rejected |
| OQ-5 | If the date changes between preview and confirm, should the backend re-plan silently or ask the user? | Neither: confirm returns `plan_stale` and the frontend fetches a new preview, so the user sees and confirms the real plan |
| OQ-6 | What happens when `CONSENT_VERSION` changes and a user agreed to an older version? | Deferred to Week 3, when version `2027-01-v2` (hosting provider, country and email provider) ships before deployment. A Week 3 slice adds `consent_required` to `/api/me`, makes the step guard send those users to the consent screen, and lets `POST /api/onboarding/consent` accept them at any step. Not built in Week 1, because only one consent version exists |
