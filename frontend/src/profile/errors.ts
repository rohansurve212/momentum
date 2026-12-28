import type { FieldError } from "../api/client";
import { activityLabel } from "./labels";
import { WEEKDAYS } from "./options";

export interface ProfileErrors {
  /** Keyed by field; `activity:<label>` and `day_windows.<day>` point at one entry. */
  byField: Partial<Record<string, string>>;
  /** Problems that belong to no field on screen. */
  general: string[];
}

export const NO_ERRORS: ProfileErrors = { byField: {}, general: [] };

const SIMPLE_FIELDS = [
  "goal",
  "preferred_days",
  "default_window",
  "realistic_minutes",
  "timezone",
  "quiet_hours",
];

/** A backend message without Pydantic's prefix. */
export function cleanMessage(msg: string): string {
  return msg.replace(/^Value error, /, "");
}

/** `activities` and `days` are what was sent and shown, to resolve the positions in `loc`. */
function fieldFor(loc: FieldError["loc"], activities: string[], days: number[]): string | null {
  const [root, name, part] = loc;
  if (root !== "body" || typeof name !== "string") return null;
  if (SIMPLE_FIELDS.includes(name)) return name;
  if (name === "activities") {
    const activity = typeof part === "number" ? activities[part] : undefined;
    return activity === undefined ? name : `activity:${activity}`;
  }
  if (name === "fallback") return part === "minutes" ? "fallback_minutes" : "fallback_activity";
  if (name === "day_windows" && days.some((day) => String(day) === part)) {
    return `day_windows.${part}`;
  }
  return null;
}

export function toProfileErrors(
  fields: FieldError[],
  activities: string[],
  days: number[],
): ProfileErrors {
  const errors: ProfileErrors = { byField: {}, general: [] };
  for (const { loc, msg } of fields) {
    const message = cleanMessage(msg);
    const field = fieldFor(loc, activities, days);
    if (field === null) {
      errors.general.push(message);
      continue;
    }
    const text = field.startsWith("activity:")
      ? `${activityLabel(field.slice("activity:".length))}: ${message}`
      : message;
    const earlier = errors.byField[field];
    errors.byField[field] = earlier ? `${earlier}. ${text}` : text;
  }
  return errors;
}

// In the order the fields appear on screen. `null` where the message says enough by itself.
const FIELD_NAMES: [key: string, name: string | null][] = [
  ["goal", "Main goal"],
  ["activities", "Activities"],
  ["activity:", null],
  ["custom_activity", null],
  ["preferred_days", "Days"],
  ["realistic_minutes", "Busy-day minutes"],
  ["default_window", "Usual time"],
  ...WEEKDAYS.map(
    (day): [string, string] => [`day_windows.${day.value}`, `Time on ${day.label}`],
  ),
  ["fallback_activity", "Plan B activity"],
  ["fallback_minutes", "Plan B minutes"],
  ["timezone", "Time zone"],
  ["quiet_hours", "Quiet hours"],
];

/** The id of the element on screen that an error belongs to. */
export function fieldId(key: string): string {
  return `field-${encodeURIComponent(key)}`;
}

export function summaryItems(byField: ProfileErrors["byField"]): { key: string; text: string }[] {
  return FIELD_NAMES.flatMap(([field, name]) =>
    Object.keys(byField)
      .filter((key) => (field.endsWith(":") ? key.startsWith(field) : key === field))
      .map((key) => ({ key, text: name ? `${name}: ${byField[key]}` : `${byField[key]}` })),
  );
}
