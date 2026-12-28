import { apiRequest } from "./client";

export type OnboardingStep = "consent" | "readiness" | "profile" | "plan" | "complete";

export interface Me {
  id: string;
  email: string;
  display_name: string | null;
  onboarding_step: OnboardingStep;
  is_paused: boolean;
}

export function getMe(): Promise<Me> {
  return apiRequest<Me>("/api/me");
}

export function logout(): Promise<void> {
  return apiRequest<void>("/api/auth/logout", { method: "POST" });
}
