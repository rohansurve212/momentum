import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { errorResponse, jsonResponse } from "../test/factories";
import { apiRequest, setUnauthorizedHandler } from "./client";

const fetchMock = vi.fn<typeof fetch>();

describe("apiRequest", () => {
  const onUnauthorized = vi.fn();
  let restoreHandler: () => void;

  beforeEach(() => {
    vi.stubGlobal("fetch", fetchMock);
    restoreHandler = setUnauthorizedHandler(onUnauthorized);
  });

  afterEach(() => {
    restoreHandler();
    vi.unstubAllGlobals();
    vi.resetAllMocks();
  });

  it.each(["GET", "POST", "PUT", "PATCH", "DELETE"])(
    "sends the CSRF header and same-origin credentials on %s",
    async (method) => {
      fetchMock.mockResolvedValue(jsonResponse(200, {}));

      await apiRequest("/api/thing", { method });

      const init = fetchMock.mock.calls[0][1];
      expect(new Headers(init?.headers).get("X-Requested-With")).toBe("momentum");
      expect(init?.credentials).toBe("same-origin");
      expect(init?.method).toBe(method);
    },
  );

  it.each([
    ["sets a JSON Content-Type when none is given", undefined, "application/json"],
    ["leaves a given Content-Type alone", { "Content-Type": "text/plain" }, "text/plain"],
  ])("%s", async (_name, headers, expected) => {
    fetchMock.mockResolvedValue(jsonResponse(200, {}));

    await apiRequest("/api/thing", { method: "POST", body: "{}", headers });

    const init = fetchMock.mock.calls[0][1];
    expect(new Headers(init?.headers).get("Content-Type")).toBe(expected);
  });

  it("returns nothing for a 204", async () => {
    fetchMock.mockResolvedValue(new Response(null, { status: 204 }));

    await expect(apiRequest("/api/thing")).resolves.toBeUndefined();
  });

  it("parses the error shape", async () => {
    const fields = [{ loc: ["body", "goal"], msg: "Bad" }];
    fetchMock.mockResolvedValue(
      jsonResponse(409, {
        error: { code: "wrong_step", message: "No", current_step: "profile", fields },
      }),
    );

    await expect(apiRequest("/api/thing")).rejects.toMatchObject({
      status: 409,
      code: "wrong_step",
      currentStep: "profile",
      fields,
    });
    expect(onUnauthorized).not.toHaveBeenCalled();
  });

  it("calls the unauthorized handler on a 401", async () => {
    fetchMock.mockResolvedValue(errorResponse(401, "not_authenticated"));

    await expect(apiRequest("/api/thing")).rejects.toMatchObject({ status: 401 });
    expect(onUnauthorized).toHaveBeenCalledOnce();
  });

  it.each([
    ["a non-JSON error", new Response("Bad gateway", { status: 502 }), 502, "unknown_error"],
    ["a non-JSON success", new Response("<html>", { status: 200 }), 200, "invalid_response"],
  ])("turns %s into an ApiError", async (_name, response, status, code) => {
    fetchMock.mockResolvedValue(response);

    await expect(apiRequest("/api/thing")).rejects.toMatchObject({ status, code });
  });

  it("turns a network failure into an ApiError", async () => {
    fetchMock.mockRejectedValue(new TypeError("offline"));

    await expect(apiRequest("/api/thing")).rejects.toMatchObject({
      status: 0,
      code: "network_error",
    });
  });
});
