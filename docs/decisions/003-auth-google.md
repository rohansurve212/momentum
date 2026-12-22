# Decision 003: Sign in with Google only

Date: 2026-12-19
Status: accepted
Related: spec 002 v3 (Google sign-in and onboarding), `docs/content/consent-2026-12-v1.md`

## Decision

Users sign in with Google (OpenID Connect), using Authlib's Starlette integration. Access is limited to an allowlist of emails. Sessions are server-side rows with an opaque token in an HttpOnly cookie.

## Options considered

- **Google sign-in (chosen):** no passwords to store, no email sending needed to log in, free while the Google project stays in testing mode with basic scopes, and OAuth/OIDC is a recognised skill. Cost: every user needs a Google account.
- **Magic link via Resend:** no passwords either, but Resend only sends to the account owner's address until a domain is verified, and I don't own a domain yet.
- **Email and password:** more security surface (hashing, resets, lockouts) for no benefit at this scale.
- **Sign in with Apple:** requires the paid Apple Developer Program; not worth it for a handful of users.

## Consequences

- A Google Cloud project with an OAuth client is needed (setup steps in `docs/week1-guide.md`).
- Users are keyed by Google's `sub`, not by email.
- A magic link can be added later as a second sign-in method if users without Google accounts need access.
- The allowlist is checked only at sign-in. Removing someone from `ALLOWED_EMAILS` doesn't end their existing sessions; to remove access immediately, delete their `sessions` rows by hand (spec 002 OQ-2).
- Because users are keyed by `sub`, a different Google account arriving with an email another user already has is refused with `account_conflict` and resolved by hand (spec 002 OQ-1).
- Testing on a real phone waits for the HTTPS deployment in Week 3, because Google accepts plain-http redirect URIs only on localhost.
- Google is named as a third party in the consent text. Changing or adding a sign-in method means a new consent version.
