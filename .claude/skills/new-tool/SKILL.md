---
name: new-tool
description: Use when adding or changing a function in backend/app/tools/ or the route that calls it. Steps for schema, tool, one commit, route, error mapping and tests.
---

# Adding a tool

Follow the order below. CLAUDE.md's hard rules and spec 002's conventions apply throughout.
Examples to copy: `app/tools/onboarding.py` (writes) and `app/tools/today.py` (a read that
also writes).

## 1. Before coding

- Read the slice and its spec. Check the spec's paths and names against the repo and list
  mismatches as questions.
- Estimate changed application lines. Over about 300, propose a split.

## 2. Schema: `app/schemas/<area>.py`

- Pydantic models for the input and the output.
- Wire formats: dates `YYYY-MM-DD` (`IsoDate`), times `HH:MM` (`LocalTime`, `TimeWindow`).
- No error message repeats a submitted value.

## 3. Tool: `app/tools/<area>.py`

- Signature: `(db, user_id, request)`, returning a Pydantic model.
- If it writes: `lock_user_at_step(db, user_id, ...)` comes first. If it only reads:
  `require_step`.
- The clock is `auth.utc_now()`, called through the module. Read it once, after the lock.
- Append-only rows (`checkins`, `decisions`) set `created_at` from that reading. The column
  default is the transaction's start, which is before the lock, so "latest" could be wrong.
- Core `UPDATE`s set `updated_at` from that reading too.
- Every query on user-owned rows filters by `user_id`.
- Refusals are typed exceptions that carry no submitted values.

## 4. One commit

Only the outermost tool a route calls runs `db.commit()`, once, after building the response.
Helpers flush or only add, and never commit.

## 5. Route: `app/api/<area>.py`

- Thin: one tool per route, with `CurrentUser` and `DbSession`.
- No imports from `app.db` or `app.models`.
- Register a new router in `app/main.py`.

## 6. Errors

A new refusal needs all three: the exception in the tool, a handler registered in
`app/api/errors.py`, and a row in spec 002's error table. Logs record user ids only.

## 7. Tests: `tests/integration/test_<area>.py`

- Rows come from `factories.py`. Use `freeze`, `sign_in` or `sign_in_completed`, and `CSRF`
  for state-changing requests.
- Cover success, 401, `wrong_step`, each error, and that a refused call saves nothing.
- Where order matters, move the frozen clock on between calls.
- For security and privacy tests, remove the protection once and confirm the test fails.
  Do it one filter at a time: rows that another condition already excludes prove nothing.

## 8. Finish

`make lint` and `make test`.
