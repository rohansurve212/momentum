import { useSearchParams } from "react-router-dom";

import styles from "./SignIn.module.css";

const FALLBACK_MESSAGE = "Sign-in didn't work. Please try again.";

const MESSAGES: Record<string, string> = {
  cancelled: "Sign-in was cancelled. Select Continue with Google to try again.",
  auth_failed: FALLBACK_MESSAGE,
  email_not_verified:
    "Google hasn't verified the email address on that account. Verify it with Google, or use a different account.",
  account_conflict:
    "This email is already linked to a different Google account. Ask the person who invited you to fix it.",
  unavailable:
    "Something Momentum needs isn't responding right now. Please try again in a few minutes.",
};

function errorMessage(code: string | null): string | null {
  if (code === null) return null;
  // hasOwn, so a code like "toString" doesn't match an inherited property.
  return Object.hasOwn(MESSAGES, code) ? MESSAGES[code] : FALLBACK_MESSAGE;
}

export function SignIn() {
  const [searchParams] = useSearchParams();
  const message = errorMessage(searchParams.get("error"));

  return (
    <main>
      <h1>Momentum</h1>
      {message && (
        <p role="alert" className={styles.error}>
          {message}
        </p>
      )}
      {/* A full page load: the backend redirects to Google. */}
      <a className={styles.google} href="/api/auth/google/login">
        Continue with Google
      </a>
    </main>
  );
}
