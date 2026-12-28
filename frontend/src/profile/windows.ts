import { WINDOW_PRESETS, type PresetKey } from "./options";

export interface TimeRange {
  start: string;
  end: string;
}

/** What is chosen on screen. `start` and `end` are only read for custom times. */
export interface WindowChoice extends TimeRange {
  preset: PresetKey | null;
}

export const NO_WINDOW: WindowChoice = { preset: null, start: "", end: "" };

/** The wire form of a time input's value, which may carry seconds. */
export function toHHMM(value: string): string {
  return value.slice(0, 5);
}

export function toTimeRange(choice: WindowChoice): TimeRange {
  const preset = WINDOW_PRESETS.find((option) => option.value === choice.preset);
  const { start, end } = preset && preset.value !== "custom" ? preset : choice;
  return { start: toHHMM(start), end: toHHMM(end) };
}

/** The preset with exactly these times, or custom. */
export function toWindowChoice({ start, end }: TimeRange): WindowChoice {
  const preset = WINDOW_PRESETS.find((option) => option.start === start && option.end === end);
  return { preset: preset?.value ?? "custom", start, end };
}
