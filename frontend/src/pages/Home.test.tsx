import { fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { App } from "../App";
import {
  errorResponse,
  jsonResponse,
  makeCurrentPlan,
  makeMe,
  makeSession,
} from "../test/factories";

const fetchMock = vi.fn<typeof fetch>();

const PAUSE_LINE = "Momentum won't suggest any activity until you confirm you're ready.";

async function renderHome({ isPaused = false, plan = makeCurrentPlan() } = {}) {
  const me = makeMe({ onboarding_step: "complete", is_paused: isPaused });
  fetchMock.mockImplementation((input) =>
    Promise.resolve(jsonResponse(200, input === "/api/me" ? me : plan)),
  );
  render(
    <MemoryRouter initialEntries={["/"]}>
      <App />
    </MemoryRouter>,
  );
  await screen.findByRole("heading", { name: "Momentum" });
}

const checkbox = () => screen.queryByRole("checkbox", { name: /checked with a health/ });
const confirmButton = () => screen.queryByRole<HTMLButtonElement>("button", { name: "Confirm" });
const click = (element: Element) => fireEvent.click(element);

describe("Home", () => {
  beforeEach(() => {
    vi.stubGlobal("fetch", fetchMock);
  });

  afterEach(() => {
    vi.unstubAllGlobals();
    vi.resetAllMocks();
  });

  it("lists the plan in date order, starting on the first session's date", async () => {
    await renderHome({
      plan: makeCurrentPlan([
        makeSession({
          local_date: "2026-12-24",
          activity: "yoga",
          planned_minutes: 30,
          window: { start: "18:00", end: "20:00" },
        }),
        makeSession(),
      ]),
    });

    expect(screen.getByText(/^Your plan starts on/).textContent).toMatch(/Tuesday,? 22 December$/);
    const items = screen.getAllByRole("listitem").map((item) => item.textContent);
    expect(items).toEqual([
      expect.stringMatching(/^Tuesday,? 22 December: Walking, 20 minutes, 07:00–09:00$/),
      expect.stringMatching(/^Thursday,? 24 December: Yoga, 30 minutes, 18:00–20:00$/),
    ]);
    expect(screen.queryByText(PAUSE_LINE)).toBeNull();
    expect(checkbox()).toBeNull();
  });

  it("clears the pause only once ticked and confirmed", async () => {
    await renderHome({ isPaused: true });
    expect(screen.getByText(PAUSE_LINE)).toBeTruthy();
    expect(confirmButton()!.disabled).toBe(true);
    click(checkbox()!);
    expect(fetchMock).not.toHaveBeenCalledWith(
      "/api/onboarding/readiness/clear",
      expect.anything(),
    );
    fetchMock.mockResolvedValueOnce(jsonResponse(200, { paused: false }));

    click(confirmButton()!);

    await vi.waitFor(() => expect(screen.queryByText(PAUSE_LINE)).toBeNull());
    expect(checkbox()).toBeNull();
    expect(fetchMock).toHaveBeenLastCalledWith(
      "/api/onboarding/readiness/clear",
      expect.objectContaining({ method: "POST", body: JSON.stringify({ confirmed: true }) }),
    );
  });

  it("hides the checkbox when there is no readiness pause to clear", async () => {
    await renderHome({ isPaused: true });
    click(checkbox()!);
    fetchMock.mockResolvedValueOnce(errorResponse(409, "no_active_readiness_pause"));

    click(confirmButton()!);

    await vi.waitFor(() => expect(checkbox()).toBeNull());
    expect(confirmButton()).toBeNull();
    expect(screen.queryByRole("alert")).toBeNull();
    // The server still reports a pause, so the message stays.
    expect(screen.getByText(PAUSE_LINE)).toBeTruthy();
  });

  it("drops the pause message when it was already cleared elsewhere", async () => {
    await renderHome({ isPaused: true });
    click(checkbox()!);
    fetchMock
      .mockResolvedValueOnce(errorResponse(409, "no_active_readiness_pause"))
      .mockResolvedValueOnce(jsonResponse(200, makeMe({ onboarding_step: "complete" })));

    click(confirmButton()!);

    await vi.waitFor(() => expect(screen.queryByText(PAUSE_LINE)).toBeNull());
    expect(checkbox()).toBeNull();
  });

  it("keeps the checkbox and says so when clearing fails", async () => {
    await renderHome({ isPaused: true });
    click(checkbox()!);
    fetchMock.mockRejectedValueOnce(new TypeError("offline"));

    click(confirmButton()!);

    expect((await screen.findByRole("alert")).textContent).toContain("That didn't save");
    expect(confirmButton()!.disabled).toBe(false);
  });
});
