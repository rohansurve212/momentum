import { fireEvent, render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { App } from "../App";
import {
  errorResponse,
  jsonResponse,
  makeCurrentPlan,
  makeMe,
  makePreview,
  makeSession,
  validationResponse,
} from "../test/factories";

const fetchMock = vi.fn<typeof fetch>();

async function renderPlan(preview = makePreview()) {
  fetchMock
    .mockResolvedValueOnce(jsonResponse(200, makeMe({ onboarding_step: "plan" })))
    .mockResolvedValueOnce(jsonResponse(200, preview));
  render(
    <MemoryRouter initialEntries={["/onboarding/plan"]}>
      <App />
    </MemoryRouter>,
  );
  await screen.findByRole("heading", { name: "Your plan" });
}

const session = (number: number) => within(screen.getByRole("group", { name: `Session ${number}` }));
const select = (number: number, name: string) =>
  session(number).getByRole<HTMLSelectElement>("combobox", { name });
const minutes = (number: number) =>
  session(number).getByRole<HTMLInputElement>("spinbutton", { name: "Minutes" });
const change = (element: Element, value: string) => fireEvent.change(element, { target: { value } });
const click = (element: Element) => fireEvent.click(element);
const confirm = () => click(screen.getByRole("button", { name: "Confirm plan" }));
const sentBody = (): unknown => {
  const [, init] = fetchMock.mock.calls.find(([path]) => path === "/api/onboarding/plan/confirm")!;
  return JSON.parse(init!.body as string);
};
const requestedPaths = () => fetchMock.mock.calls.map(([path]) => path);

/** The home screen's two requests, for tests that reach it. */
function homeLoads() {
  fetchMock
    .mockResolvedValueOnce(jsonResponse(200, makeMe({ onboarding_step: "complete" })))
    .mockResolvedValueOnce(jsonResponse(200, makeCurrentPlan()));
}

/** The text a screen reader adds to `element`, from `aria-describedby`. */
function description(element: Element): string {
  const id = element.getAttribute("aria-describedby");
  return (id && document.getElementById(id)?.textContent) || "";
}

describe("PlanPreview", () => {
  beforeEach(() => {
    vi.stubGlobal("fetch", fetchMock);
  });

  afterEach(() => {
    vi.unstubAllGlobals();
    vi.resetAllMocks();
  });

  it("offers every date in the range and every activity", async () => {
    await renderPlan();

    const dates = within(select(1, "Date")).getAllByRole<HTMLOptionElement>("option");
    expect(dates.map((option) => option.value)).toEqual(
      [22, 23, 24, 25, 26, 27].map((day) => `2026-12-${day}`),
    );
    const activities = within(select(1, "Activity")).getAllByRole("option");
    expect(activities.map((option) => option.textContent)).toEqual([
      "Walking",
      "Yoga",
      "Pickleball",
    ]);
  });

  it("confirms the sessions as edited, then moves on", async () => {
    await renderPlan();
    change(select(1, "Date"), "2026-12-23");
    change(select(1, "Activity"), "Pickleball");
    change(minutes(1), "45");
    click(session(1).getByRole("radio", { name: /^Evening/ }));
    fetchMock.mockResolvedValueOnce(jsonResponse(200, {}));
    homeLoads();

    confirm();

    expect(await screen.findByRole("heading", { name: "Momentum" })).toBeTruthy();
    expect(sentBody()).toEqual({
      sessions: [
        makeSession({
          local_date: "2026-12-23",
          activity: "Pickleball",
          planned_minutes: 45,
          window: { start: "18:00", end: "20:00" },
        }),
        // Untouched, including its custom times.
        makeSession({
          local_date: "2026-12-24",
          activity: "yoga",
          window: { start: "09:15", end: "10:00" },
        }),
      ],
    });
  });

  it("removes a session, but never the last one", async () => {
    await renderPlan();

    click(screen.getByRole("button", { name: "Remove session 1" }));

    expect(select(1, "Activity").value).toBe("yoga");
    const remove = screen.getByRole<HTMLButtonElement>("button", { name: "Remove session 1" });
    expect(remove.disabled).toBe(true);
    expect(screen.queryByRole("group", { name: "Session 2" })).toBeNull();
  });

  it("fetches a new preview after plan_stale and says so", async () => {
    await renderPlan();
    change(minutes(1), "45");
    fetchMock.mockResolvedValueOnce(errorResponse(409, "plan_stale")).mockResolvedValueOnce(
      jsonResponse(
        200,
        makePreview({
          range: { start: "2026-12-23", end: "2026-12-27" },
          sessions: [makeSession({ local_date: "2026-12-23" })],
        }),
      ),
    );

    confirm();

    expect((await screen.findByRole("alert")).textContent).toContain("The date has changed");
    expect(select(1, "Date").value).toBe("2026-12-23");
    expect(minutes(1).value).toBe("20");
    expect(screen.queryByRole("group", { name: "Session 2" })).toBeNull();
    expect(requestedPaths().filter((path) => path === "/api/onboarding/plan/preview")).toHaveLength(
      2,
    );
    // The new plan can be confirmed.
    const button = screen.getByRole<HTMLButtonElement>("button", { name: "Confirm plan" });
    expect(button.disabled).toBe(false);
  });

  it("shows each validation error on its session and field", async () => {
    await renderPlan();
    fetchMock.mockResolvedValueOnce(
      validationResponse([
        { loc: ["body", "sessions", 1, "local_date"], msg: "Only one session per date" },
        { loc: ["body", "sessions", 0, "window"], msg: "Value error, End must be after start" },
        { loc: ["body", "sessions"], msg: "Something else" },
      ]),
    );

    confirm();

    const summary = await screen.findByRole("alert");
    expect(within(summary).getAllByRole("listitem").map((item) => item.textContent)).toEqual([
      "Session 1 time: End must be after start",
      "Session 2 date: Only one session per date",
      "Something else",
    ]);
    expect(description(select(2, "Date"))).toBe("Only one session per date");
    expect(description(session(1).getByRole("group", { name: "Time" }))).toBe(
      "End must be after start",
    );
    click(within(summary).getByRole("link", { name: /Session 2 date/ }));
    expect(document.activeElement).toBe(select(2, "Date"));
  });

  it("says so when the save fails", async () => {
    await renderPlan();
    fetchMock.mockRejectedValueOnce(new TypeError("offline"));

    confirm();

    expect((await screen.findByRole("alert")).textContent).toContain("That didn't save");
  });

  it("follows the server's step when confirming from the wrong one", async () => {
    await renderPlan();
    fetchMock.mockResolvedValueOnce(
      jsonResponse(409, { error: { code: "wrong_step", current_step: "complete" } }),
    );
    homeLoads();

    confirm();

    expect(await screen.findByRole("heading", { name: "Momentum" })).toBeTruthy();
  });

  it("offers to try again when the preview fails to load", async () => {
    fetchMock
      .mockResolvedValueOnce(jsonResponse(200, makeMe({ onboarding_step: "plan" })))
      .mockResolvedValueOnce(errorResponse(503, "database_unavailable"))
      .mockResolvedValueOnce(jsonResponse(200, makePreview()));
    render(
      <MemoryRouter initialEntries={["/onboarding/plan"]}>
        <App />
      </MemoryRouter>,
    );

    click(await screen.findByRole("button", { name: "Try again" }));

    expect(await screen.findByRole("heading", { name: "Your plan" })).toBeTruthy();
  });
});
