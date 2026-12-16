# Spec 000: Repository bootstrap

Status: draft for review
Owner: Rohan
Related: Momentum design doc; implementation plan, Week 0

## Goal

Create an empty but fully wired monorepo. It runs locally with one command, passes CI on `main`, and enforces the architecture rules from day one. No product features.

## Non-goals

- No auth, data models, policy, LLM calls, scheduler or PWA yet.
- No deployment (that is Week 3).

## Stack (decided)

| Area | Choice |
| --- | --- |
| Backend language | Python 3.12, managed with `uv` |
| API framework | FastAPI, settings via `pydantic-settings` |
| Database | PostgreSQL 16 in Docker Compose |
| ORM / migrations | SQLAlchemy 2 (sync sessions, `psycopg` 3 driver), Alembic |
| Frontend | React + TypeScript (strict), Vite, React Router, Vitest (see `docs/decisions/001-frontend.md`) |
| Backend quality | pytest, Hypothesis, ruff (lint + format), mypy (strict on `app/`), import-linter |
| Frontend quality | ESLint, `tsc --noEmit`, Vitest |
| Hooks | pre-commit |
| CI | GitHub Actions |

Sync SQLAlchemy is chosen deliberately: it keeps tests and the agent loop simple. Revisit only if a measured need appears.

## Folder layout

```
momentum/
  backend/
    pyproject.toml
    alembic.ini
    migrations/              # Alembic env + versions/
    app/
      main.py                # FastAPI app factory, /health route
      config.py              # Settings (pydantic-settings)
      db.py                  # engine + session factory
      api/                   # HTTP routes only; call app.tools
      tools/                 # typed functions; the only code that uses app.db
      policy/                # pure decision + validation logic
      llm/                   # LLM client (empty until Week 5)
      agent/                 # weekly-review agent (empty until Week 7)
      scheduler/             # decision points, outbox (empty until Week 3)
      notifications/         # email / web push senders (empty until Week 3)
      mcp_server/            # MCP server (empty until Week 9)
    tests/
      unit/  property/  integration/
  frontend/
    package.json  vite.config.ts  tsconfig.json
    src/                     # App shell, router, api client
  evals/
    datasets/  runners/  results/  reports/
  docs/
    specs/  decisions/  agent-log.md
  .claude/
    skills/                  # added from Week 2
    settings.json
  .github/workflows/ci.yml
  docker-compose.yml
  Makefile
  .pre-commit-config.yaml
  .env.example
  CLAUDE.md
  AGENTS.md
  README.md
```

Empty packages get an `__init__.py` and a one-line docstring saying what will live there and in which week.

## Commands (Makefile)

| Command | Does |
| --- | --- |
| `make setup` | `uv sync` in backend, `npm ci` in frontend, install pre-commit hooks |
| `make dev` | Start Postgres (Compose), run Alembic upgrade, start uvicorn with reload on :8000 and Vite on :5173 |
| `make test` | Backend pytest + frontend Vitest |
| `make lint` | ruff, ruff format --check, mypy, import-linter, ESLint, tsc |
| `make migrate` | `alembic upgrade head` |
| `make eval` | Placeholder: prints "No eval suites yet" and exits 0 |

## Behavior

1. All backend routes are mounted under `/api` (`APIRouter(prefix="/api")`). `GET /api/health` returns `{"status": "ok", "db": "ok"}` after running `SELECT 1`. If the database is unreachable it returns HTTP 503 with `"db": "error"`.
2. The frontend home page calls `/api/health` through the Vite dev proxy. The proxy forwards `/api` to `http://localhost:8000` with no path rewrite. The page shows "Momentum is running" with the DB status.
3. Settings are read from environment variables. `.env.example` lists `DATABASE_URL`, `TEST_DATABASE_URL`, `APP_ENV`, and `ANTHROPIC_API_KEY` (unused until Week 5, commented). Real `.env` is git-ignored. `make setup` copies `.env.example` to `.env` only if `.env` does not already exist; it never overwrites an existing `.env`.
4. Alembic has one empty initial revision and runs cleanly against an empty database.

## Databases

Postgres runs as one Compose container locally with two databases: `momentum` (dev, `DATABASE_URL`) and `momentum_test` (tests, `TEST_DATABASE_URL`). `momentum_test` is created by a Compose init script. The integration test suite runs `alembic upgrade head` against `TEST_DATABASE_URL` once, in a session-scoped pytest fixture, rather than relying on a separate migration step in CI. `make migrate` runs `alembic upgrade head` against `DATABASE_URL` only. In CI, the Postgres service container sets `POSTGRES_DB: momentum_test` directly, since CI only needs the test database — the init script is not used there; the backend job does not run a separate "upgrade test DB" step and relies on the same fixture.

## Claude Code safety config

`.claude/settings.json` is created in Week 0 with a deny rule preventing Claude Code from reading `.env` files (deny `Read` on `**/.env` and `**/.env.local`). Nothing else is configured yet.

## Architecture rules (enforced by import-linter)

| Contract | Rule |
| --- | --- |
| Pure policy | `app.policy` must not import `app.llm`, `app.db`, `app.tools`, `sqlalchemy`, `httpx`, `anthropic` |
| Data access | `app.agent`, `app.llm`, `app.mcp_server`, `app.api` must not import `app.db` (they go through `app.tools`) |
| LLM isolation | Only `app.llm` may import `anthropic` |

## CI (GitHub Actions)

- Triggers: pull requests and pushes to `main`.
- Backend job: Postgres 16 service container, `uv sync`, ruff, mypy, import-linter, Alembic upgrade, pytest.
- Frontend job: `npm ci`, ESLint, `tsc --noEmit`, Vitest, `vite build`.
- Rules-sync job: a small script fails if the text between `<!-- core-rules:start -->` and `<!-- core-rules:end -->` differs between CLAUDE.md and AGENTS.md.

## Tests required

- `/health` returns 200 with a working database (integration test against `TEST_DATABASE_URL`).
- `/health` returns 503 when the session factory raises (unit test with dependency override).
- Frontend: the home page renders the status from a mocked fetch.
- import-linter contracts pass, and a deliberately bad import in a scratch test file would fail (verify once by hand, do not commit it).

## Acceptance criteria

- [ ] `make setup && make dev` works on a clean machine with Docker, uv and Node installed
- [ ] `make test` and `make lint` pass locally
- [ ] CI is green on `main`
- [ ] Browser at http://localhost:5173 shows "Momentum is running" and DB ok
- [ ] README explains setup in under 15 lines

## Open questions for the plan review

- None expected. If Claude Code proposes extra libraries, ask why before accepting.
