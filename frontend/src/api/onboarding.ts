import type { OnboardingStep } from "./auth";
import { apiRequest } from "./client";

export type Goal = "routine" | "energy" | "active_ageing" | "keep_up_family" | "less_stress";

export interface ProfileRequest {
  goal: Goal | null;
  activities: string[];
  preferred_days: number[];
  default_window: { start: string; end: string };
  day_windows: Record<string, { start: string; end: string }>;
  realistic_minutes: number;
  fallback: { activity: string; minutes: number };
  timezone: string;
  quiet_hours: { start: string; end: string };
}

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

export function putProfile(profile: ProfileRequest): Promise<StepResponse> {
  return apiRequest<StepResponse>("/api/onboarding/profile", {
    method: "PUT",
    body: JSON.stringify(profile),
  });
}

export function clearReadinessPause(): Promise<{ paused: boolean }> {
  return apiRequest<{ paused: boolean }>("/api/onboarding/readiness/clear", {
    method: "POST",
    body: JSON.stringify({ confirmed: true }),
  });
}
