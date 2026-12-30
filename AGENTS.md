# AGENTS.md

Instructions for any coding agent (Codex, Claude Code, others) working in this repository. CLAUDE.md holds the same core rules plus Claude Code specifics; the block between the core-rules markers must stay identical in both files (CI checks this).

## Project

Momentum: a mobile-first web app that helps adults keep a realistic exercise routine. The LLM proposes, the deterministic policy decides, the user approves. Specs are in `docs/specs/`; read the relevant one before changing code.

## Setup and checks

- `make setup`, then `make dev`
- Before finishing any task: `make lint` and `make test` must pass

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

## Layout

- `backend/app/api` routes, `backend/app/tools` data access, `backend/app/policy` pure rules, `backend/app/llm` LLM client, `backend/app/agent` weekly-review agent, `backend/app/scheduler` nudges, `backend/app/mcp_server` MCP server
- `frontend/src` React app
- `evals/` datasets, runners, results, reports
