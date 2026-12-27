import { useState } from "react";
import { useNavigate } from "react-router-dom";

import { logout } from "../api/auth";
import styles from "./SignedIn.module.css";

/** Temporary: S11 routes signed-in users by onboarding step. */
export function SignedIn({ email }: { email: string }) {
  const navigate = useNavigate();
  const [pending, setPending] = useState(false);
  const [failed, setFailed] = useState(false);

  async function signOut() {
    setPending(true);
    setFailed(false);
    try {
      await logout();
      await navigate("/sign-in", { replace: true });
    } catch {
      setFailed(true);
      setPending(false);
    }
  }

  return (
    <main>
      <h1>Momentum</h1>
      <p className={styles.email}>Signed in as {email}</p>
      {failed && <p role="alert">Couldn't sign you out. Please try again.</p>}
      <button type="button" disabled={pending} onClick={() => void signOut()}>
        Sign out
      </button>
    </main>
  );
}
