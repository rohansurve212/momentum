import type { FieldError } from "../api/client";
import { cleanMessage } from "../profile/errors";

const FIELD_NAMES = {
  local_date: "date",
  activity: "activity",
  planned_minutes: "minutes",
  window: "time",
};

export type SessionField = keyof typeof FIELD_NAMES;

export interface PlanErrors {
  /** Keyed by `sessionKey`. */
  byField: Partial<Record<string, string>>;
  /** The error summary's links, in screen order. */
  items: { key: string; text: string }[];
  /** Problems that belong to no field on screen. */
  general: string[];
}

export function sessionKey(rowId: number, field: SessionField): string {
  return `session.${rowId}.${field}`;
}

/** `rowIds` are the rows in the order they were sent, to resolve the positions in `loc`. */
export function toPlanErrors(fields: FieldError[], rowIds: number[]): PlanErrors {
  const byField: PlanErrors["byField"] = {};
  const general: string[] = [];
  for (const { loc, msg } of fields) {
    const [root, list, index, field] = loc;
    const known =
      root === "body" &&
      list === "sessions" &&
      typeof index === "number" &&
      index < rowIds.length &&
      typeof field === "string" &&
      Object.hasOwn(FIELD_NAMES, field);
    if (!known) {
      general.push(cleanMessage(msg));
      continue;
    }
    const key = sessionKey(rowIds[index], field as SessionField);
    const earlier = byField[key];
    byField[key] = earlier ? `${earlier}. ${cleanMessage(msg)}` : cleanMessage(msg);
  }
  const items = rowIds.flatMap((rowId, position) =>
    Object.entries(FIELD_NAMES).flatMap(([field, name]) => {
      const key = sessionKey(rowId, field as SessionField);
      const message = byField[key];
      return message ? [{ key, text: `Session ${position + 1} ${name}: ${message}` }] : [];
    }),
  );
  return { byField, items, general };
}
