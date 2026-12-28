import { fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { App } from "../App";
import { errorResponse, jsonResponse, makeConsent, makeMe } from "../test/factories";

const fetchMock = vi.fn<typeof fetch>();

function renderConsent() {
  fetchMock
    .mockResolvedValueOnce(jsonResponse(200, makeMe()))
    .mockResolvedValueOnce(jsonResponse(200, makeConsent()));
  render(
    <MemoryRouter initialEntries={["/onboarding/consent"]}>
      <App />
    </MemoryRouter>,
  );
}

const agreeButton = () => screen.findByRole("button", { name: "I agree" });

describe("Consent", () => {
  beforeEach(() => {
    vi.stubGlobal("fetch", fetchMock);
  });

  afterEach(() => {
    vi.unstubAllGlobals();
    vi.resetAllMocks();
  });

  it("renders the Markdown and drops raw HTML", async () => {
    fetchMock
      .mockResolvedValueOnce(jsonResponse(200, makeMe()))
      .mockResolvedValueOnce(
        jsonResponse(
          200,
          makeConsent({
            text_markdown:
              '# Title\n\n<img src="x" onerror="alert(1)">\n\n[link](javascript:alert(1))',
          }),
        ),
      );
    render(
      <MemoryRouter initialEntries={["/onboarding/consent"]}>
        <App />
      </MemoryRouter>,
    );

    expect(await screen.findByRole("heading", { name: "Title" })).toBeTruthy();
    expect(document.querySelector("img")).toBeNull();
    expect(screen.getByText("link").getAttribute("href")).toBe("");
  });

  it("sends the version shown and moves on to the readiness check", async () => {
    renderConsent();
    fetchMock.mockResolvedValueOnce(jsonResponse(200, { onboarding_step: "readiness" }));

    fireEvent.click(await agreeButton());

    expect(await screen.findByRole("heading", { name: "Readiness check" })).toBeTruthy();
    expect(fetchMock).toHaveBeenLastCalledWith(
      "/api/onboarding/consent",
      expect.objectContaining({ body: JSON.stringify({ consent_version: "2026-12-v1" }) }),
    );
  });

  it("reloads the text when its version has changed", async () => {
    renderConsent();
    fetchMock
      .mockResolvedValueOnce(errorResponse(422, "consent_version_mismatch"))
      .mockResolvedValueOnce(
        jsonResponse(200, makeConsent({ version: "v2", text_markdown: "# New text" })),
      );

    fireEvent.click(await agreeButton());

    expect(await screen.findByRole("heading", { name: "New text" })).toBeTruthy();
    expect(screen.getByRole("alert").textContent).toContain("This text has changed.");
    expect((await agreeButton()).hasAttribute("disabled")).toBe(false);
  });

  it("goes to the step the server names on wrong_step", async () => {
    renderConsent();
    fetchMock.mockResolvedValueOnce(
      jsonResponse(409, { error: { code: "wrong_step", current_step: "profile" } }),
    );

    fireEvent.click(await agreeButton());

    expect(await screen.findByRole("heading", { name: "Your profile" })).toBeTruthy();
  });
});
