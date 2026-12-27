import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it } from "vitest";

import { SignIn } from "./SignIn";

function renderAt(path: string) {
  render(
    <MemoryRouter initialEntries={[path]}>
      <SignIn />
    </MemoryRouter>,
  );
}

describe("SignIn", () => {
  it.each([
    ["cancelled", "Sign-in was cancelled. Select Continue with Google to try again."],
    ["auth_failed", "Sign-in didn't work. Please try again."],
    [
      "email_not_verified",
      "Google hasn't verified the email address on that account. Verify it with Google, or use a different account.",
    ],
    [
      "account_conflict",
      "This email is already linked to a different Google account. Ask the person who invited you to fix it.",
    ],
    [
      "unavailable",
      "Something Momentum needs isn't responding right now. Please try again in a few minutes.",
    ],
    ["something_else", "Sign-in didn't work. Please try again."],
    ["toString", "Sign-in didn't work. Please try again."],
  ])("shows the message for error=%s", (code, message) => {
    renderAt(`/sign-in?error=${code}`);

    expect(screen.getByRole("alert").textContent).toBe(message);
  });

  it("shows no message without an error code", () => {
    renderAt("/sign-in");

    expect(screen.queryByRole("alert")).toBeNull();
  });

  it("links to the backend login route", () => {
    renderAt("/sign-in");

    const link = screen.getByRole("link", { name: "Continue with Google" });
    expect(link.getAttribute("href")).toBe("/api/auth/google/login");
  });
});
