import { fireEvent, render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { App } from "../App";
import { jsonResponse, makeMe } from "../test/factories";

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
});
