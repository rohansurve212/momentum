import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { App } from "../App";
import type { OnboardingStep } from "../api/auth";
import {
  errorResponse,
  jsonResponse,
  makeConsent,
  makeCurrentPlan,
  makeMe,
  makePreview,
} from "../test/factories";

const fetchMock = vi.fn<typeof fetch>();

function renderAt(path: string) {
  render(
    <MemoryRouter initialEntries={[path]}>
      <App />
    </MemoryRouter>,
  );
}

function signedInAt(step: OnboardingStep) {
  const bodies: Record<string, unknown> = {
    "/api/me": makeMe({ onboarding_step: step }),
    "/api/onboarding/consent": makeConsent(),
    "/api/onboarding/plan/preview": makePreview(),
    "/api/plan/current": makeCurrentPlan(),
  };
  fetchMock.mockImplementation((input) =>
    Promise.resolve(jsonResponse(200, bodies[input as string])),
  );
}

const SCREENS: [OnboardingStep, string][] = [
  ["consent", "Before you start"],
  ["readiness", "Readiness check"],
  ["profile", "Your profile"],
  ["plan", "Your plan"],
  ["complete", "Momentum"],
];

describe("StepGuard", () => {
  beforeEach(() => {
    vi.stubGlobal("fetch", fetchMock);
  });

  afterEach(() => {
    vi.unstubAllGlobals();
    vi.resetAllMocks();
  });

  it.each(SCREENS)("shows the %s screen at /, with a sign-out button", async (step, heading) => {
    signedInAt(step);

    renderAt("/");

    expect(await screen.findByRole("heading", { name: heading })).toBeTruthy();
    expect(screen.getByRole("button", { name: "Sign out" })).toBeTruthy();
  });

  it.each([
    ["/onboarding/plan", "consent", "Before you start"],
    ["/onboarding/consent", "profile", "Your profile"],
    ["/onboarding/readiness", "complete", "Momentum"],
  ] as const)("redirects %s to the %s step", async (path, step, heading) => {
    signedInAt(step);

    renderAt(path);

    expect(await screen.findByRole("heading", { name: heading })).toBeTruthy();
  });

  it.each(["/", "/onboarding/readiness"])("sends a signed-out user from %s", async (path) => {
    fetchMock.mockResolvedValue(errorResponse(401, "not_authenticated"));

    renderAt(path);

    expect(await screen.findByRole("link", { name: "Continue with Google" })).toBeTruthy();
  });
});
