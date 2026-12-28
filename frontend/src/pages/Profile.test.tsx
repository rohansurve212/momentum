import { fireEvent, render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { App } from "../App";
import {
  errorResponse,
  jsonResponse,
  makeMe,
  makePreview,
  validationResponse,
} from "../test/factories";

const fetchMock = vi.fn<typeof fetch>();

async function renderProfile() {
  fetchMock.mockResolvedValueOnce(jsonResponse(200, makeMe({ onboarding_step: "profile" })));
  render(
    <MemoryRouter initialEntries={["/onboarding/profile"]}>
      <App />
    </MemoryRouter>,
  );
  await screen.findByRole("heading", { name: "Your profile" });
}

const checkbox = (name: string) => screen.getByRole<HTMLInputElement>("checkbox", { name });
const customInput = () => screen.getByRole<HTMLInputElement>("textbox", { name: "Add your own" });

function addCustom(label: string) {
  fireEvent.change(customInput(), { target: { value: label } });
  fireEvent.click(screen.getByRole("button", { name: "Add" }));
}

function chosen(): string[] {
  const list = screen.queryByRole("list", { name: "Chosen activities" });
  if (!list) return [];
  return within(list)
    .getAllByRole("listitem")
    .map((item) => item.textContent.replace(/Remove$/, ""));
}

function fillRequired() {
  fireEvent.click(checkbox("Yoga"));
  addCustom("Pickleball");
  fireEvent.click(checkbox("Wednesday"));
  fireEvent.click(checkbox("Monday"));
  fireEvent.click(screen.getByRole("radio", { name: "20 minutes" }));
  fireEvent.click(screen.getByRole("radio", { name: /^Morning/ }));
}

/** The plan screen asks for a preview as soon as it opens. */
const expectPreview = () =>
  fetchMock.mockResolvedValueOnce(jsonResponse(200, makePreview()));

const save = () => fireEvent.click(screen.getByRole("button", { name: "Save and continue" }));
const requestedPaths = () => fetchMock.mock.calls.map(([path]) => path);

/** The text a screen reader adds to `element`, from `aria-describedby`. */
function description(element: Element): string {
  const id = element.getAttribute("aria-describedby");
  return (id && document.getElementById(id)?.textContent) || "";
}

const group = (name: string) => screen.getByRole("group", { name });

describe("Profile", () => {
  beforeEach(() => {
    vi.stubGlobal("fetch", fetchMock);
  });

  afterEach(() => {
    vi.unstubAllGlobals();
    vi.restoreAllMocks();
    vi.resetAllMocks();
  });

  it("starts with no preference for the goal and nothing else chosen", async () => {
    await renderProfile();

    const radios = screen.getAllByRole<HTMLInputElement>("radio");
    expect(radios.filter((radio) => radio.checked)).toEqual([
      screen.getByRole("radio", { name: "No preference" }),
    ]);
    expect(screen.queryAllByRole("checkbox", { checked: true })).toEqual([]);
  });

  it("keeps activities in the order they were chosen", async () => {
    await renderProfile();
    fireEvent.click(checkbox("Yoga"));
    addCustom("Pickleball");
    fireEvent.click(checkbox("Walking"));

    expect(chosen()).toEqual(["Yoga", "Pickleball", "Walking"]);

    fireEvent.click(screen.getByRole("button", { name: "Remove Yoga" }));

    expect(chosen()).toEqual(["Pickleball", "Walking"]);
    expect(checkbox("Yoga").checked).toBe(false);
  });

  it("cleans a custom label before adding it", async () => {
    await renderProfile();

    addCustom("  Cafe\u0301   walk ");

    expect(chosen()).toEqual(["Caf\u00e9 walk"]);
    expect(customInput().value).toBe("");
  });

  it.each([
    ["YOGA", "Yoga"],
    [" bodyweight   Exercises ", "Bodyweight exercises"],
    ["Bodyweight", "Bodyweight exercises"],
    ["\ufb06retching", "Stretching"], // casefold expands the ligature to "st"
  ])("selects the built-in when %j is typed", async (typed, label) => {
    await renderProfile();

    addCustom(typed);

    expect(checkbox(label).checked).toBe(true);
    expect(chosen()).toEqual([label]);
  });

  it("treats dotless i as a different letter, as the backend does", async () => {
    await renderProfile();

    addCustom("sw\u0131mming");

    expect(checkbox("Swimming").checked).toBe(false);
    expect(chosen()).toEqual(["sw\u0131mming"]);
  });

  it.each([
    ["Pickleball", "PICKLEBALL"],
    ["Stra\u00dfenlauf", "STRASSENLAUF"],
    ["\u03a3\u03bf\u03c6\u03cc\u03c2", "\u03c3\u03bf\u03c6\u03cc\u03c3"],
  ])("skips %j typed again as %j", async (first, again) => {
    await renderProfile();
    addCustom(first);

    addCustom(again);

    expect(chosen()).toEqual([first]);
    expect(screen.getByRole("status").textContent).toContain("already chosen");
  });

  it("stops at 8 activities", async () => {
    await renderProfile();
    for (let index = 1; index <= 8; index += 1) addCustom(`Sport ${index}`);

    expect(checkbox("Walking").disabled).toBe(true);
    expect(screen.getByRole<HTMLButtonElement>("button", { name: "Add" }).disabled).toBe(true);

    fireEvent.keyDown(customInput(), { key: "Enter" });

    expect(chosen()).toHaveLength(8);
  });

  it("adds on Enter without submitting the form", async () => {
    await renderProfile();
    fireEvent.change(customInput(), { target: { value: "Pickleball" } });

    const notCancelled = fireEvent.keyDown(customInput(), { key: "Enter" });

    expect(notCancelled).toBe(false);
    expect(chosen()).toEqual(["Pickleball"]);
  });

  it("asks for start and end only for custom times", async () => {
    await renderProfile();
    const usual = within(screen.getByRole("group", { name: "When are you usually free?" }));
    expect(usual.queryByLabelText("Start")).toBeNull();

    fireEvent.click(usual.getByRole("radio", { name: "Custom times" }));
    fireEvent.change(usual.getByLabelText("Start"), { target: { value: "06:15:30" } });

    expect(usual.getByLabelText<HTMLInputElement>("Start").value).toBe("06:15");
    expect(usual.getByLabelText("End")).toBeTruthy();
  });

  it("offers day overrides for preferred days, and drops them with the day", async () => {
    await renderProfile();
    const override = () =>
      screen.queryByRole<HTMLInputElement>("checkbox", {
        name: "Use a different time on Tuesday",
      });
    expect(override()).toBeNull();
    fireEvent.click(checkbox("Tuesday"));
    fireEvent.click(override()!);
    expect(screen.getByRole("group", { name: "Time on Tuesday" })).toBeTruthy();

    fireEvent.click(checkbox("Tuesday"));
    fireEvent.click(checkbox("Tuesday"));

    expect(override()!.checked).toBe(false);
    expect(screen.queryByRole("group", { name: "Time on Tuesday" })).toBeNull();
  });

  it("starts plan B as 10 minutes of walking, and returns to walking if removed", async () => {
    await renderProfile();
    const activity = screen.getByRole<HTMLSelectElement>("combobox", { name: "Activity" });
    expect(activity.value).toBe("walking");
    expect(screen.getByRole<HTMLInputElement>("spinbutton", { name: "Minutes" }).value).toBe("10");
    fireEvent.click(checkbox("Yoga"));
    fireEvent.change(activity, { target: { value: "yoga" } });

    fireEvent.click(checkbox("Yoga"));

    expect(activity.value).toBe("walking");
  });

  it.each(["America/Toronto", "UTC"])("prefills the browser's time zone, %s", async (zone) => {
    const options = new Intl.DateTimeFormat().resolvedOptions();
    vi.spyOn(Intl.DateTimeFormat.prototype, "resolvedOptions").mockReturnValue({
      ...options,
      timeZone: zone,
    });

    await renderProfile();

    expect(screen.getByRole<HTMLSelectElement>("combobox", { name: "Time zone" }).value).toBe(zone);
  });

  it("starts quiet hours at 21:00 to 07:00", async () => {
    await renderProfile();
    const quiet = within(screen.getByRole("group", { name: "Quiet hours" }));

    expect(quiet.getByLabelText<HTMLInputElement>("Start").value).toBe("21:00");
    expect(quiet.getByLabelText<HTMLInputElement>("End").value).toBe("07:00");
  });

  it("saves the profile and moves to the plan", async () => {
    await renderProfile();
    fillRequired();
    fireEvent.click(checkbox("Use a different time on Wednesday"));
    const wednesday = within(group("Time on Wednesday"));
    fireEvent.click(wednesday.getByRole("radio", { name: "Custom times" }));
    fireEvent.change(wednesday.getByLabelText("Start"), { target: { value: "16:00:00" } });
    fireEvent.change(wednesday.getByLabelText("End"), { target: { value: "17:30" } });
    fetchMock.mockResolvedValueOnce(jsonResponse(200, { onboarding_step: "plan" }));
    expectPreview();

    save();

    expect(await screen.findByRole("heading", { name: "Your plan" })).toBeTruthy();
    const [path, init] = fetchMock.mock.calls[1];
    expect([path, init?.method]).toEqual(["/api/onboarding/profile", "PUT"]);
    expect(JSON.parse(init?.body as string)).toEqual({
      goal: null,
      activities: ["yoga", "Pickleball"],
      preferred_days: [0, 2],
      default_window: { start: "07:00", end: "09:00" },
      day_windows: { "2": { start: "16:00", end: "17:30" } },
      realistic_minutes: 20,
      fallback: { activity: "walking", minutes: 10 },
      timezone: new Intl.DateTimeFormat().resolvedOptions().timeZone,
      quiet_hours: { start: "21:00", end: "07:00" },
    });
  });

  it("sends nothing until the required fields are filled in", async () => {
    await renderProfile();
    save();
    fireEvent.click(screen.getByRole("radio", { name: "20 minutes" }));
    fireEvent.click(screen.getByRole("radio", { name: /^Morning/ }));

    save();

    expect(description(group("Activities"))).toBe("Choose at least one activity");
    expect(description(group("Days that suit you"))).toBe("Choose at least one day");
    expect(requestedPaths()).toEqual(["/api/me"]);
  });

  it("does not save while a typed activity has not been added", async () => {
    await renderProfile();
    fillRequired();
    fireEvent.change(customInput(), { target: { value: "Padel" } });

    save();

    fireEvent.click(
      screen.getByRole("link", { name: "Select Add to include this activity, or clear the box." }),
    );
    expect(document.activeElement).toBe(customInput());
    expect(description(customInput())).toBe(
      "Select Add to include this activity, or clear the box.",
    );
    expect(requestedPaths()).toEqual(["/api/me"]);

    fireEvent.change(customInput(), { target: { value: "" } });
    expect(description(customInput())).toBe("");
    fetchMock.mockResolvedValueOnce(jsonResponse(200, { onboarding_step: "plan" }));
    expectPreview();
    save();

    expect(await screen.findByRole("heading", { name: "Your plan" })).toBeTruthy();
  });

  it("shows each backend message next to its field, using loc", async () => {
    await renderProfile();
    fillRequired();
    fireEvent.click(checkbox("Use a different time on Monday"));
    fireEvent.click(within(group("Time on Monday")).getByRole("radio", { name: /^Lunch/ }));
    const at = (msg: string, ...loc: (string | number)[]) => ({ loc: ["body", ...loc], msg });
    fetchMock.mockResolvedValueOnce(
      validationResponse([
        at("Goal problem", "goal"),
        at("Value error, Activities must be unique", "activities"),
        at("Value error, Use 2 to 30 characters", "activities", 1),
        at("Days problem", "preferred_days", 0),
        at("Window problem", "default_window", "start"),
        at("Monday problem", "day_windows", "0"),
        at("Minutes problem", "realistic_minutes"),
        at("Plan B problem", "fallback"),
        at("Plan B minutes problem", "fallback", "minutes"),
        at("Zone problem", "timezone"),
        at("Quiet problem", "quiet_hours"),
        at("Something else", "unknown"),
      ]),
    );

    save();

    await screen.findByText("Goal problem");
    const described = [
      [group("Your main goal (optional)"), "Goal problem"],
      [group("Activities"), "Activities must be unique"],
      [
        screen.getByRole("button", { name: "Remove Pickleball" }),
        "Pickleball: Use 2 to 30 characters",
      ],
      [group("Days that suit you"), "Days problem"],
      [group("When are you usually free?"), "Window problem"],
      [group("Time on Monday"), "Monday problem"],
      [group("On a busy day, how long can you realistically be active?"), "Minutes problem"],
      [screen.getByRole("combobox", { name: "Activity" }), "Plan B problem"],
      [screen.getByRole("spinbutton", { name: "Minutes" }), "Plan B minutes problem"],
      [screen.getByRole("combobox", { name: "Time zone" }), "Zone problem"],
      [group("Quiet hours"), "Quiet problem"],
    ] as const;
    for (const [element, text] of described) expect(description(element)).toBe(text);
    const items = within(screen.getByRole("alert")).getAllByRole("listitem");
    expect(items.map((item) => item.textContent)).toEqual([
      "Main goal: Goal problem",
      "Activities: Activities must be unique",
      "Pickleball: Use 2 to 30 characters",
      "Days: Days problem",
      "Busy-day minutes: Minutes problem",
      "Usual time: Window problem",
      "Time on Monday: Monday problem",
      "Plan B activity: Plan B problem",
      "Plan B minutes: Plan B minutes problem",
      "Time zone: Zone problem",
      "Quiet hours: Quiet problem",
      "Something else", // belongs to no field, so it is not a link
    ]);
    expect(within(screen.getByRole("alert")).getAllByRole("link")).toHaveLength(11);
  });

  it("moves focus to the error summary after each failed save", async () => {
    await renderProfile();
    fillRequired();
    fetchMock.mockResolvedValueOnce(errorResponse(503, "database_unavailable"));
    save();
    const summary = await screen.findByRole("alert");
    expect(document.activeElement).toBe(summary);

    customInput().focus();
    fetchMock.mockResolvedValueOnce(
      validationResponse([{ loc: ["body", "timezone"], msg: "Zone problem" }]),
    );
    save();

    const link = await screen.findByRole("link", { name: "Time zone: Zone problem" });
    expect(document.activeElement).toBe(screen.getByRole("alert"));
    expect(screen.getByRole("alert").textContent).toContain(
      "Please check the highlighted answers.",
    );
    expect(link).toBeTruthy();
  });

  it("moves focus from each listed error to its field", async () => {
    await renderProfile();
    fillRequired();
    fireEvent.click(checkbox("Use a different time on Monday"));
    fireEvent.click(within(group("Time on Monday")).getByRole("radio", { name: /^Lunch/ }));
    const at = (...loc: (string | number)[]) => ({ loc: ["body", ...loc], msg: "Problem" });
    fetchMock.mockResolvedValueOnce(
      validationResponse([
        at("activities"),
        at("activities", 1),
        at("preferred_days"),
        at("day_windows", "0"),
        at("fallback", "minutes"),
        at("quiet_hours"),
      ]),
    );
    save();
    await screen.findByRole("alert");

    const targets = [
      ["Activities: Problem", checkbox("Walking")],
      ["Pickleball: Problem", screen.getByRole("button", { name: "Remove Pickleball" })],
      ["Days: Problem", checkbox("Monday")],
      [
        "Time on Monday: Problem",
        within(group("Time on Monday")).getByRole("radio", { name: /^Lunch/ }),
      ],
      ["Plan B minutes: Problem", screen.getByRole("spinbutton", { name: "Minutes" })],
      ["Quiet hours: Problem", within(group("Quiet hours")).getByLabelText("Start")],
    ] as const;
    for (const [name, target] of targets) {
      const followed = fireEvent.click(screen.getByRole("link", { name }));
      expect(followed).toBe(false);
      expect(document.activeElement).toBe(target);
    }
  });

  it("keeps the answers when saving fails", async () => {
    await renderProfile();
    fillRequired();
    fetchMock.mockResolvedValueOnce(errorResponse(503, "database_unavailable"));

    save();

    expect((await screen.findByRole("alert")).textContent).toContain("didn't save");
    expect(chosen()).toEqual(["Yoga", "Pickleball"]);
    expect(screen.getByRole<HTMLButtonElement>("button", { name: "Save and continue" }).disabled)
      .toBe(false);
  });

  it("goes to the step the server names", async () => {
    await renderProfile();
    fillRequired();
    fetchMock.mockResolvedValueOnce(
      jsonResponse(409, { error: { code: "wrong_step", current_step: "plan" } }),
    );
    expectPreview();

    save();

    expect(await screen.findByRole("heading", { name: "Your plan" })).toBeTruthy();
  });
});
