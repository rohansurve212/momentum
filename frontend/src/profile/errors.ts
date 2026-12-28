import type { FieldError } from "../api/client";
import { activityLabel } from "./labels";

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
    const message = msg.replace(/^Value error, /, "");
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
