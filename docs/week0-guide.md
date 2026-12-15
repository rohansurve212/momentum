# Week 0 guide

Goal: by the end of Week 0, `make dev` runs the app and database, `make test` passes, and CI is green on `main`. About 6 hours over three sessions.

## Session 1: accounts, tools and review (about 2 hours)

### Accounts and tools

- [ ] Create an empty **public** GitHub repo named `momentum` (no README, no .gitignore; the scaffold adds them)
- [ ] Anthropic Console: create an API key for Momentum and set a monthly spend limit. Not needed until Week 5; store it in a password manager, never in the repo
- [ ] Claude Code installed and signed in (`claude --version`)
- [ ] `uv` installed (`uv --version`), Python 3.12 available (`uv python install 3.12`)
- [ ] Node LTS (`node --version`) and npm
- [ ] Docker Desktop running (`docker compose version`)
- [ ] Transactional email account (Postmark, Resend or SendGrid) with a verified sender, sandbox mode. Not needed until Week 3, but sender verification can take a day

### Review the drafts in this folder

Edit them until they say what you want. They are yours now.

- [ ] `docs/specs/000-bootstrap.md`: stack, layout, commands, acceptance criteria
- [ ] `CLAUDE.md`: read every hard rule; delete anything you don't agree with
- [ ] `AGENTS.md`: same core rules block (must stay identical to CLAUDE.md)
- [ ] `docs/decisions/001-frontend.md`

Then:

```
cd momentum
git init -b main
git add .
git commit -m "Add bootstrap spec, agent instructions and first decision record"
git remote add origin git@github.com:<you>/momentum.git
git push -u origin main
```

## Session 2: scaffold with Claude Code (about 2-3 hours)

Start Claude Code in the `momentum` folder and switch to **plan mode** (Shift+Tab until it shows plan mode).

### Prompt 1: plan only

```
Read CLAUDE.md and docs/specs/000-bootstrap.md. Plan the scaffold described in the spec.

Give me:
1. The files you will create, grouped by step.
2. Every dependency you will add, with one line on why.
3. Anything in the spec that is ambiguous or that you would change, as questions.

Do not write any code yet.
```

### Review the plan before approving

- [ ] Layout matches the spec exactly (backend/, frontend/, evals/, docs/)
- [ ] No extra libraries you didn't expect (ask why for each one)
- [ ] Sync SQLAlchemy with psycopg 3, not async
- [ ] The three import-linter contracts are in the plan
- [ ] CI has the backend, frontend and rules-sync jobs
- [ ] Answer its questions; update the spec if the answer changes it

### Prompt 2 onward: build in steps

Approve the plan, then go one step at a time. After each step, run the check yourself and read the diff before continuing.

```
Implement step 1 only: backend skeleton (pyproject, app package with empty modules, config, db, /health route, Alembic with an empty initial revision) plus docker-compose.yml for Postgres. Add the /health tests from the spec. Stop when `uv run pytest` passes.
```

```
Implement step 2 only: the frontend (Vite React TS strict, React Router, home page calling /api/health through the dev proxy, Vitest test with mocked fetch, ESLint). Stop when lint, typecheck, test and build pass.
```

```
Implement step 3 only: tooling. Makefile with the commands in the spec, ruff, mypy strict on app/, import-linter with the three contracts, pre-commit config, .env.example, .gitignore, README. Stop when `make lint` and `make test` pass.
```

```
Implement step 4 only: GitHub Actions CI with the backend, frontend and rules-sync jobs from the spec, including the script that compares the core-rules blocks in CLAUDE.md and AGENTS.md.
```

Commit after each step with a clear message. Push and check that CI goes green.

### Verify the guardrails once (don't commit)

- [ ] Add `import app.llm` inside `app/policy/__init__.py`, run `make lint`, confirm import-linter fails, then revert
- [ ] Change one word inside the core-rules block of AGENTS.md only, confirm the rules-sync check fails, then revert

## Session 3: start Week 1 (about 2 hours)

- [ ] Log any agent mistakes from Session 2 in `docs/agent-log.md`
- [ ] Write `docs/specs/001-data-model.md` and `docs/specs/002-onboarding.md` (ask Claude for drafts if useful, then edit them yourself)
- [ ] Plan mode, then build the models and the first real migration

## Week 0 is done when

- [ ] `make setup && make dev` works and the browser shows "Momentum is running" with DB ok
- [ ] `make test` and `make lint` pass
- [ ] CI is green on `main`
- [ ] Both guardrail checks were verified to fail on purpose
