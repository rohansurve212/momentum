import { useEffect, useState, type ReactNode } from "react";

import { getMe, type Me } from "../api/auth";
import { ApiError } from "../api/client";

interface RequireUserProps {
  children: (user: Me) => ReactNode;
}

export function RequireUser({ children }: RequireUserProps) {
  const [user, setUser] = useState<Me | null>(null);
  const [failed, setFailed] = useState(false);
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    let active = true;
    getMe().then(
      (me) => {
        if (active) setUser(me);
      },
      (error: unknown) => {
        // A 401 is handled by the fetch wrapper, which goes to /sign-in.
        if (active && !(error instanceof ApiError && error.status === 401)) setFailed(true);
      },
    );
    return () => {
      active = false;
    };
  }, [attempt]);

  function retry() {
    setFailed(false);
    setAttempt((previous) => previous + 1);
  }

  if (user) return children(user);
  if (failed) {
    return (
      <main>
        <p role="alert">We can't reach Momentum right now.</p>
        <button type="button" onClick={retry}>
          Try again
        </button>
      </main>
    );
  }
  return (
    <main>
      <p role="status">Loading…</p>
    </main>
  );
}
