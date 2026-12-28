import { fireEvent, render, screen } from "@testing-library/react";
import { BrowserRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { App } from "../App";
import { errorResponse, jsonResponse, makeMe } from "../test/factories";

const fetchMock = vi.fn<typeof fetch>();
const PATH = "/onboarding/readiness";

// BrowserRouter, so a test can see what reaches the real URL.
async function renderReadiness() {
  fetchMock.mockResolvedValueOnce(jsonResponse(200, makeMe({ onboarding_step: "readiness" })));
  window.history.replaceState(null, "", PATH);
  render(
    <BrowserRouter>
      <App />
    </BrowserRouter>,
  );
  await screen.findByRole("heading", { name: "Readiness check" });
}

function answer(choices: ("Yes" | "No")[]) {
  choices.forEach((choice, index) => {
    fireEvent.click(screen.getAllByRole("radio", { name: choice })[index]);
  });
}

const continueButton = () => screen.getByRole("button", { name: "Continue" });
const profileHeading = () => screen.findByRole("heading", { name: "Your profile" });
const requestedPaths = () => fetchMock.mock.calls.map(([path]) => path);

function respondPaused(paused: boolean) {
  fetchMock.mockResolvedValueOnce(jsonResponse(200, { paused, onboarding_step: "profile" }));
}

async function reachPausedScreen() {
  await renderReadiness();
  respondPaused(true);
  answer(["No", "Yes", "No", "No"]);
  fireEvent.click(continueButton());
  return screen.findByRole("checkbox");
}

describe("Readiness", () => {
  beforeEach(() => {
    vi.stubGlobal("fetch", fetchMock);
  });

  afterEach(() => {
    vi.unstubAllGlobals();
    vi.restoreAllMocks();
    vi.resetAllMocks();
  });

  it("does not submit until every question is answered", async () => {
    await renderReadiness();
    answer(["No", "No", "No"]);

    fireEvent.click(continueButton());

    expect(requestedPaths()).toEqual(["/api/me"]);
  });

  it("sends the answers in order and moves on when not paused", async () => {
    await renderReadiness();
    respondPaused(false);
    answer(["No", "Yes", "No", "Yes"]);

    fireEvent.click(continueButton());

    expect(await profileHeading()).toBeTruthy();
    expect(fetchMock).toHaveBeenLastCalledWith(
      "/api/onboarding/readiness",
      expect.objectContaining({ body: JSON.stringify({ answers: [false, true, false, true] }) }),
    );
  });

  it("shows the paused message and an unticked checkbox", async () => {
    const checkbox = await reachPausedScreen();

    expect(screen.getByText(/check with a health professional before/)).toBeTruthy();
    expect((checkbox as HTMLInputElement).checked).toBe(false);
  });

  it("keeps the pause when Continue is selected without the tick", async () => {
    await reachPausedScreen();

    fireEvent.click(continueButton());

    expect(await profileHeading()).toBeTruthy();
    expect(requestedPaths()).not.toContain("/api/onboarding/readiness/clear");
  });

  it("clears the pause only once ticked and Continue is selected", async () => {
    const checkbox = await reachPausedScreen();
    fireEvent.click(checkbox);
    expect(requestedPaths()).not.toContain("/api/onboarding/readiness/clear");
    fetchMock.mockResolvedValueOnce(jsonResponse(200, { paused: false }));

    fireEvent.click(continueButton());

    expect(await profileHeading()).toBeTruthy();
    expect(fetchMock).toHaveBeenLastCalledWith(
      "/api/onboarding/readiness/clear",
      expect.objectContaining({ body: JSON.stringify({ confirmed: true }) }),
    );
  });

  it("stays on the screen when clearing fails", async () => {
    fireEvent.click(await reachPausedScreen());
    fetchMock.mockResolvedValueOnce(errorResponse(503, "database_unavailable"));

    fireEvent.click(continueButton());

    expect((await screen.findByRole("alert")).textContent).toContain("didn't save");
    expect(screen.getByRole("checkbox")).toBeTruthy();
  });

  it.each([
    ["succeeds", () => jsonResponse(200, { paused: true, onboarding_step: "profile" })],
    ["fails", () => errorResponse(500, "internal_error")],
  ])("writes nothing about the answers when saving %s", async (_name, response) => {
    const setItem = vi.spyOn(Storage.prototype, "setItem");
    const consoleSpies = (["log", "info", "warn", "error", "debug"] as const).map((method) =>
      vi.spyOn(console, method),
    );
    await renderReadiness();
    fetchMock.mockResolvedValueOnce(response());
    answer(["Yes", "No", "Yes", "No"]);

    fireEvent.click(continueButton());
    await screen.findByText(/check with a health professional before|didn't save/);

    expect(setItem).not.toHaveBeenCalled();
    expect(window.localStorage.length).toBe(0);
    expect(window.sessionStorage.length).toBe(0);
    expect(document.cookie).toBe("");
    expect(window.location.pathname).toBe(PATH);
    expect(window.location.search + window.location.hash).toBe("");
    for (const spy of consoleSpies) expect(spy).not.toHaveBeenCalled();
  });
});
