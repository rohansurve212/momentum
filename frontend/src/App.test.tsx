import { fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { App } from "./App";
import { errorResponse, jsonResponse, makeMe } from "./test/factories";

const fetchMock = vi.fn<typeof fetch>();

function renderAt(path: string) {
  render(
    <MemoryRouter initialEntries={[path]}>
      <App />
    </MemoryRouter>,
  );
}

const signInLink = () => screen.findByRole("link", { name: "Continue with Google" });
const signOutButton = () => screen.findByRole("button", { name: "Sign out" });

describe("App", () => {
  beforeEach(() => {
    vi.stubGlobal("fetch", fetchMock);
  });

  afterEach(() => {
    vi.unstubAllGlobals();
    vi.resetAllMocks();
  });

  it("sends a signed-out user to the sign-in screen", async () => {
    fetchMock.mockResolvedValue(errorResponse(401, "not_authenticated"));

    renderAt("/");

    expect(await signInLink()).toBeTruthy();
  });

  it("shows a signed-in user their email", async () => {
    fetchMock.mockResolvedValue(jsonResponse(200, makeMe()));

    renderAt("/");

    expect(await screen.findByText("Signed in as ana@example.com")).toBeTruthy();
  });

  it("signs out and returns to the sign-in screen", async () => {
    fetchMock
      .mockResolvedValueOnce(jsonResponse(200, makeMe()))
      .mockResolvedValueOnce(new Response(null, { status: 204 }));
    renderAt("/");

    fireEvent.click(await signOutButton());

    expect(await signInLink()).toBeTruthy();
    expect(fetchMock).toHaveBeenLastCalledWith(
      "/api/auth/logout",
      expect.objectContaining({ method: "POST" }),
    );
  });

  it("stays signed in and says so when sign-out fails", async () => {
    fetchMock
      .mockResolvedValueOnce(jsonResponse(200, makeMe()))
      .mockResolvedValueOnce(errorResponse(503, "database_unavailable"));
    renderAt("/");

    fireEvent.click(await signOutButton());

    const alert = await screen.findByRole("alert");
    expect(alert.textContent).toBe("Couldn't sign you out. Please try again.");
    expect((await signOutButton()).hasAttribute("disabled")).toBe(false);
  });

  it("offers a retry, not sign-in, when the user can't be loaded", async () => {
    fetchMock
      .mockResolvedValueOnce(errorResponse(503, "database_unavailable"))
      .mockResolvedValueOnce(jsonResponse(200, makeMe()));
    renderAt("/");

    const alert = await screen.findByRole("alert");
    expect(alert.textContent).toBe("We can't reach Momentum right now.");
    fireEvent.click(screen.getByRole("button", { name: "Try again" }));

    expect(await screen.findByText("Signed in as ana@example.com")).toBeTruthy();
  });

  it.each([
    ["/not-invited", "You're not on the invite list"],
    ["/no-such-page", "Page not found"],
  ])("shows %s without calling the API", (path, heading) => {
    renderAt(path);

    expect(screen.getByRole("heading", { name: heading })).toBeTruthy();
    expect(fetchMock).not.toHaveBeenCalled();
  });
});
