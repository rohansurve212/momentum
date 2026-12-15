# Decision 001: Frontend framework

Date: 2026-12-14
Status: accepted

## Decision

Use React + TypeScript (strict) with Vite for the frontend, built as a mobile-first PWA (PWA features from Week 4).

## Options considered

- **React + TypeScript (chosen):** stronger signal for full-stack roles, mature PWA and web-push examples, clear separation between API and UI. Cost: more code for the agent to write and for me to review.
- **HTMX + server templates:** Python-only and faster to build, but less frontend portfolio value and a less common pattern for the roles I am targeting.

## Consequences

- The backend is a pure JSON API under `/api`.
- Frontend checks (ESLint, tsc, Vitest, build) run in CI from Week 0.
- Keep the UI small: a few screens, large tap targets, no design system beyond basic CSS.
