# Week 1 guide: data model, Google sign-in and onboarding

Goal: a person on the allowlist signs in with Google, finishes onboarding and sees a confirmed week 1 plan. About 12 hours over 13 small slices. Specs: `docs/specs/001-data-model.md` and `docs/specs/002-onboarding.md`; the slices are in `docs/specs/week1-slices.md`.

## Before slice S1 (about 45 minutes)

- [ ] Read both specs and `docs/content/consent-2026-12-v1.md`. Edit anything you disagree with; they're yours.
- [ ] Commit the docs on a branch and open a pull request, so CI runs on docs too:

```
git checkout -b week1-specs
git add docs
git commit -m "Add Week 1 specs, consent text and auth decision"
git push -u origin week1-specs
```

Merge it on GitHub once CI is green, then `git checkout main && git pull`.

### Google Cloud setup (needed before slice S5)

Google renames these screens from time to time; the steps stay the same.

1. Go to https://console.cloud.google.com and create a project named `momentum`.
2. Open **Google Auth Platform** (it may still be called **OAuth consent screen**).
3. Branding: app name `Momentum`, your email as support and developer contact.
4. Audience: **External**, publishing status **Testing**. Add your own Google account as a test user.
5. Clients: create an OAuth client of type **Web application**.
   - Authorized JavaScript origin: `http://localhost:5173`
   - Authorized redirect URI: `http://localhost:5173/api/auth/google/callback`
6. Copy the client ID and secret into your local `.env` (never into `.env.example` or chat):

```
GOOGLE_CLIENT_ID=...
GOOGLE_CLIENT_SECRET=...
GOOGLE_REDIRECT_URI=http://localhost:5173/api/auth/google/callback
SESSION_SECRET=<output of: python3 -c "import secrets; print(secrets.token_urlsafe(48))">
ALLOWED_EMAILS=your.email@gmail.com
FRONTEND_URL=http://localhost:5173
```

## How to work through the slices

Week 1 is split into 13 slices in `docs/specs/week1-slices.md`. Do them in the order shown there, about one hour each. Each slice is one branch and one pull request.

### For every slice

1. Start from an up-to-date `main`:

```
git checkout main && git pull
git checkout -b s<N>-<short-name>        # for example s1-users-sessions
```

2. Start Claude Code in plan mode (`claude --permission-mode plan`) and paste this prompt, with the slice number filled in:

```
Read CLAUDE.md and slice S<N> in docs/specs/week1-slices.md, plus the spec sections it lists. Plan only this slice.

Give me:
1. The files you'll create or change.
2. Any dependency you'd add, with a reason.
3. An estimate of changed lines, not counting tests and lockfiles.
4. Anything ambiguous in the spec.

Don't build anything outside this slice. Don't write code yet.
```

3. Review the plan. If the estimate is well over about 300 lines, ask: "This is too big. Propose how to split it into two smaller steps." Then approve.
4. When it's done, check the size and read the diff file by file:

```
git diff --stat main
git diff main -- <one file at a time>
```

5. Run `make lint && make test` yourself, commit, push, open a pull request, wait for green CI, then merge on GitHub.
6. `/clear` in Claude Code before the next slice. Log any agent mistakes in `docs/agent-log.md`.

### Slice-specific notes

- **S1 to S3 (database):** each slice adds its own revision. Also run `cd backend && uv run alembic upgrade head && uv run alembic downgrade base && uv run alembic upgrade head && uv run alembic check`. Check each downgrade is real code, not `pass`.
- **S4 and S5 (auth):** read these diffs most carefully. Confirm only the token hash is stored, cookie flags match the spec, tests mock Google, and no tokens, secrets or emails are logged. Do the Google Cloud setup above before S5.
- **S5 manual check:** `make dev`, sign in at http://localhost:5173, then open http://localhost:5173/api/me. Remove your email from `ALLOWED_EMAILS`, restart, and confirm the redirect goes to `/not-invited`.
- **S7 (plan template):** ask for the tests first and check the expected plans by hand, especially the Saturday case, the 7-day cap and the Thursday-with-Monday-only case, before letting it implement.
- **S8:** confirm readiness answers appear nowhere in the database, logs or responses. Make sure `docs/content/consent-2026-12-v1.md` exists first.
- **S6 and S11 to S13 (screens):** check each screen in the browser and in its phone-size device view before merging.

## Friday review (about 30 minutes)

- [ ] Fill in `docs/agent-log.md`; turn any repeated mistake into a CLAUDE.md and AGENTS.md rule
- [ ] Record a 2-minute clip: sign in, onboarding, confirmed plan
- [ ] Tick off Week 1 in the implementation plan

## Week 1 is done when

- [ ] You can sign in with Google, finish onboarding and see your confirmed plan
- [ ] A non-allowlisted email reaches the not-invited page and creates no user
- [ ] A readiness "yes" creates a pause, and the checkbox clears it
- [ ] `make lint` and `make test` pass and CI is green on `main`
