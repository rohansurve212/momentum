# Decision 002: Pin TypeScript to 5.x

Date: 2026-12-16
Status: accepted

## Decision

Pin the frontend's `typescript` dependency to `^5.9.3` instead of the npm-latest `7.x` preview.

## Context

`typescript-eslint` (the parser/plugin pair used by `eslint.config.js` for type-checked linting) declares a peer dependency range of `>=4.8.4 <6.1.0`. Installing TypeScript 7.x alongside it fails dependency resolution, since `typescript-eslint` has not added support for TypeScript 7 yet.

## Consequences

- `frontend/package.json` pins `"typescript": "^5.9.3"`, the latest stable 5.x release.
- Revisit this pin once `typescript-eslint` ships a release supporting TypeScript 7.x, and upgrade both together.
