import { useOutletContext } from "react-router-dom";

import type { OnboardingStep } from "../api/auth";
import { ApiError } from "../api/client";

export const STEP_PATHS: Record<OnboardingStep, string> = {
  consent: "/onboarding/consent",
  readiness: "/onboarding/readiness",
  profile: "/onboarding/profile",
  plan: "/onboarding/plan",
  complete: "/",
};

export interface StepContext {
  /** Records the step the server reports; the guard then shows that step's screen. */
  goToStep: (step: OnboardingStep) => void;
}

export function useStep(): StepContext {
  return useOutletContext<StepContext>();
}

/** The step a `wrong_step` response names, if `error` is one. */
export function stepFromError(error: unknown): OnboardingStep | null {
  if (!(error instanceof ApiError) || error.code !== "wrong_step") return null;
  const step = error.currentStep;
  return step && Object.hasOwn(STEP_PATHS, step) ? (step as OnboardingStep) : null;
}
