import type { Me } from "../api/auth";
import type { FieldError } from "../api/client";
import type { ConsentText } from "../api/onboarding";
import type { CurrentPlan, PlanPreview, PlanSession } from "../api/plan";

export function jsonResponse(status: number, body: unknown): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

export function errorResponse(status: number, code: string): Response {
  return jsonResponse(status, { error: { code, message: "For developers" } });
}

export function validationResponse(fields: FieldError[]): Response {
  return jsonResponse(422, {
    error: { code: "validation_error", message: "Invalid input", fields },
  });
}

export function makeMe(overrides: Partial<Me> = {}): Me {
  return {
    id: "00000000-0000-0000-0000-000000000001",
    email: "ana@example.com",
    display_name: "Ana",
    onboarding_step: "consent",
    is_paused: false,
    ...overrides,
  };
}

export function makeConsent(overrides: Partial<ConsentText> = {}): ConsentText {
  return {
    version: "2026-12-v1",
    text_markdown: "# Before you start\n\nSelect **I agree** to continue.",
    ...overrides,
  };
}

export function makeSession(overrides: Partial<PlanSession> = {}): PlanSession {
  return {
    local_date: "2026-12-22",
    activity: "walking",
    planned_minutes: 20,
    window: { start: "07:00", end: "09:00" },
    ...overrides,
  };
}

export function makePreview(overrides: Partial<PlanPreview> = {}): PlanPreview {
  return {
    range: { start: "2026-12-22", end: "2026-12-27" },
    activities: ["walking", "yoga", "Pickleball"],
    sessions: [
      makeSession(),
      makeSession({
        local_date: "2026-12-24",
        activity: "yoga",
        window: { start: "09:15", end: "10:00" },
      }),
    ],
    ...overrides,
  };
}

/** A saved plan holding `sessions`, in the order given. */
export function makeCurrentPlan(sessions: PlanSession[] = makePreview().sessions): CurrentPlan {
  return {
    plan_version: 1,
    sessions: sessions.map((session, index) => ({
      ...session,
      id: `00000000-0000-0000-0000-00000000010${index}`,
      status: "planned",
    })),
  };
}
