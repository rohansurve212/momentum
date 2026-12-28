import { useState } from "react";
import { useNavigate } from "react-router-dom";

import { logout } from "../api/auth";
import styles from "./SignOutButton.module.css";

export function SignOutButton() {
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
    <footer className={styles.footer}>
      {failed && <p role="alert">Couldn't sign you out. Please try again.</p>}
      <button type="button" disabled={pending} onClick={() => void signOut()}>
        Sign out
      </button>
    </footer>
  );
}
