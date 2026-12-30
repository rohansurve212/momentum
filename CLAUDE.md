# Momentum

A mobile-first web app that helps adults who keep falling out of exercise routines pick one realistic action each day and restart after missed days. Portfolio project: built entirely with Claude Code, with an LLM check-in parser, a tool-calling weekly-review agent, evals and an MCP server.

Core principle: **the LLM proposes, the deterministic policy decides, the user approves.**

Design and plan live in docs/ (specs in `docs/specs/`, decisions in `docs/decisions/`). Read the relevant spec before starting any feature.

## Stack

- Backend: Python 3.12 (uv), FastAPI, SQLAlchemy 2 (sync, psycopg 3), Alembic, PostgreSQL 16
- Frontend: React + TypeScript (strict), Vite, React Router, Vitest
- Quality: pytest, Hypothesis, ruff, mypy, import-linter, ESLint, pre-commit, GitHub Actions

## Commands

- `make setup` install everything
- `make dev` run Postgres, backend (:8000) and frontend (:5173)
- `make test` all tests
- `make lint` all linters, type checks and import contracts
- `make migrate` apply migrations
- `make eval` run eval suites (from Week 5)

Run `make lint` and `make test` before saying a task is done.

<!-- core-rules:start -->
## Hard rules

1. `backend/app/policy/` is pure logic: no I/O, no database, no network, no LLM imports. Every rule change bumps `POLICY_VERSION` and gets unit and property tests.
2. All database access goes through `backend/app/tools/`. Routes, the agent, the LLM client and the MCP server call tools; they never import `app.db`.
3. Only `backend/app/llm/` imports the Anthropic SDK.
4. Never edit files in `evals/datasets/` unless the task explicitly asks for it.
5. Never put raw check-in text, health details or secrets in logs, emails or notification text.
6. Safety logic (pauses, safety flags, quiet hours, daily caps) is never bypassed, mocked out in production code, or decided by an LLM.
7. Unknown stays unknown: a missing check-in is stored as missing, never as inactive.
8. Do not add new dependencies without saying why in the plan.
9. Only the outermost tool function a route calls commits. Helpers flush but never commit.
10. Error responses and logs never include submitted values. Logs record user ids, never emails, tokens or request bodies.
<!-- core-rules:end -->

## Conventions

- Type hints everywhere; mypy strict on `app/`. Pydantic models for every tool input and output.
- Times: store UTC, convert with `zoneinfo` using the user's time zone. Never compare naive datetimes.
- Small functions, explicit names, no clever metaprogramming.
- Tests: unit tests next to the logic they cover in `tests/unit/`; Hypothesis tests in `tests/property/`; anything needing Postgres in `tests/integration/`.
- Commits: one logical change each, imperative message ("Add policy rule for quiet hours").
- "Shared test helpers (factories, assertion helpers) go in tests/<area>/factories.py; conftest.py holds only fixtures. Tests never import from conftest.py or from other test modules."
- Fix the factories line. It's currently wrapped in quote marks. Remove them.
- Size budget: "Keep each change under about 300 lines of application code. Screen work runs 30–60% over estimates. If an estimate is over 300, propose a split before coding."
- Specs vs the repo: "Before coding, check the spec's file paths and names against the repo, and list any mismatches as questions."
- Tests must be able to fail: "For security and privacy tests, confirm once that the test fails when the protection is removed."
- The clock: "Tools never call datetime.now(); use app.tools.auth.utc_now() through the module so tests can freeze it."
- Wire formats: "Dates YYYY-MM-DD, times HH:MM, weekdays 0 = Monday, IANA time-zone names."
- Locking: "Code that changes onboarding state or pauses locks the user row first."
- Frontend: "All API calls go through src/api/client.ts. Health answers never go into browser storage, the URL or the console."

## How to work in this repo

- Start in plan mode for anything touching policy, validator, scheduler, agent loop or migrations. List the files you will change and any ambiguity in the spec.
- Implement in small slices (model, tool, API, UI) and run tests after each.
- If the spec is unclear, ask instead of guessing.
- Do not change files outside the task's scope. Do not reformat unrelated code.
