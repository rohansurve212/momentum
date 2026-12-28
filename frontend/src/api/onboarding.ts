import type { OnboardingStep } from "./auth";
import { apiRequest } from "./client";

export type Goal = "routine" | "energy" | "active_ageing" | "keep_up_family" | "less_stress";

export interface ConsentText {
  version: string;
  text_markdown: string;
}

export interface StepResponse {
  onboarding_step: OnboardingStep;
}

export interface ReadinessResponse extends StepResponse {
  paused: boolean;
}

export function getConsent(): Promise<ConsentText> {
  return apiRequest<ConsentText>("/api/onboarding/consent");
}

export function postConsent(version: string): Promise<StepResponse> {
  return apiRequest<StepResponse>("/api/onboarding/consent", {
    method: "POST",
    body: JSON.stringify({ consent_version: version }),
  });
}

export function postReadiness(answers: boolean[]): Promise<ReadinessResponse> {
  return apiRequest<ReadinessResponse>("/api/onboarding/readiness", {
    method: "POST",
    body: JSON.stringify({ answers }),
  });
}

export function clearReadinessPause(): Promise<{ paused: boolean }> {
  return apiRequest<{ paused: boolean }>("/api/onboarding/readiness/clear", {
    method: "POST",
    body: JSON.stringify({ confirmed: true }),
  });
}
