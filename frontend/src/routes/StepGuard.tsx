import { useEffect, useState } from "react";
import { Navigate, Outlet, useLocation } from "react-router-dom";

import { getMe, type Me, type OnboardingStep } from "../api/auth";
import { ApiError } from "../api/client";
import { LoadStatus } from "../components/LoadStatus";
import { SignOutButton } from "../components/SignOutButton";
import { STEP_PATHS, type StepContext } from "./steps";

/** Lets a signed-in user see only the screen for their onboarding step. */
export function StepGuard() {
  const { pathname } = useLocation();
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

  if (!user) return <LoadStatus failed={failed} onRetry={retry} />;

  const path = STEP_PATHS[user.onboarding_step];
  if (pathname !== path) return <Navigate to={path} replace />;

  const context: StepContext = {
    goToStep: (step: OnboardingStep) => setUser({ ...user, onboarding_step: step }),
  };
  return (
    <>
      <Outlet context={context} />
      <SignOutButton />
    </>
  );
}
