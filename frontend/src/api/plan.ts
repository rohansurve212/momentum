import { apiRequest } from "./client";

export interface PlanSession {
  /** `YYYY-MM-DD`, in the user's time zone. */
  local_date: string;
  activity: string;
  planned_minutes: number;
  window: { start: string; end: string };
}

export interface PlanPreview {
  range: { start: string; end: string };
  /** The user's full list, not only the scheduled activities. */
  activities: string[];
  sessions: PlanSession[];
}

export function previewPlan(): Promise<PlanPreview> {
  return apiRequest<PlanPreview>("/api/onboarding/plan/preview", { method: "POST" });
}

/** The screen needs nothing from the reply: success means onboarding is complete. */
export function confirmPlan(sessions: PlanSession[]): Promise<unknown> {
  return apiRequest("/api/onboarding/plan/confirm", {
    method: "POST",
    body: JSON.stringify({ sessions }),
  });
}
