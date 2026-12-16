# momentum

A mobile-first web app that helps adults who keep falling out of exercise routines pick one realistic action each day and restart after missed days. The LLM proposes, the deterministic policy decides, the user approves.

## Setup

Needs Docker (running), [uv](https://docs.astral.sh/uv/) and Node.js with npm.

```
make setup   # install dependencies and git hooks, create .env
make dev     # http://localhost:5173 (API on :8000)
```

## Checks

`make test` needs Postgres running (`docker compose up -d --wait db`). `make lint` runs all linters, type checks and import contracts. `make migrate` applies migrations.

Design docs are in `docs/`.
