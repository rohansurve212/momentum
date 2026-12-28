import type { Me } from "../api/auth";
import type { ConsentText } from "../api/onboarding";

export function jsonResponse(status: number, body: unknown): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

export function errorResponse(status: number, code: string): Response {
  return jsonResponse(status, { error: { code, message: "For developers" } });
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
