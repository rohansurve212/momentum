import { useId } from "react";

import { fieldId } from "../profile/errors";
import { activityLabel } from "../profile/labels";
import type { WindowChoice } from "../profile/windows";
import { sessionKey, type PlanErrors, type SessionField } from "../plan/errors";
import { formatDate } from "../plan/format";
import forms from "../styles/forms.module.css";
import { FieldError } from "./FieldError";
import { WindowField } from "./WindowField";

export interface SessionRow {
  /** Stays with the row when others are removed. */
  id: number;
  local_date: string;
  activity: string;
  /** As typed. */
  minutes: string;
  window: WindowChoice;
}

interface SessionFieldsProps {
  row: SessionRow;
  /** Position on screen, from 1. */
  number: number;
  dates: string[];
  activities: string[];
  errors: PlanErrors["byField"];
  onChange: (row: SessionRow) => void;
  onRemove: () => void;
  canRemove: boolean;
}

export function SessionFields({
  row,
  number,
  dates,
  activities,
  errors,
  onChange,
  onRemove,
  canRemove,
}: SessionFieldsProps) {
  const errorId = useId();

  /** The props that tie a control to its error, and the message itself. */
  function field(name: SessionField) {
    const key = sessionKey(row.id, name);
    const message = errors[key];
    return {
      control: {
        id: fieldId(key),
        className: forms.control,
        "aria-invalid": message ? true : undefined,
        "aria-describedby": message ? `${errorId}-${name}` : undefined,
      },
      error: <FieldError id={`${errorId}-${name}`} message={message} />,
    };
  }

  const date = field("local_date");
  const activity = field("activity");
  const minutes = field("planned_minutes");
  const windowKey = sessionKey(row.id, "window");

  return (
    <fieldset className={forms.group}>
      <legend>Session {number}</legend>
      <label className={forms.stacked}>
        Date
        <select
          {...date.control}
          value={row.local_date}
          onChange={(event) => onChange({ ...row, local_date: event.target.value })}
        >
          {dates.map((value) => (
            <option key={value} value={value}>
              {formatDate(value)}
            </option>
          ))}
        </select>
      </label>
      {date.error}
      <label className={forms.stacked}>
        Activity
        <select
          {...activity.control}
          value={row.activity}
          onChange={(event) => onChange({ ...row, activity: event.target.value })}
        >
          {activities.map((value) => (
            <option key={value} value={value}>
              {activityLabel(value)}
            </option>
          ))}
        </select>
      </label>
      {activity.error}
      <label className={forms.stacked}>
        Minutes
        <input
          {...minutes.control}
          type="number"
          required
          min={5}
          max={180}
          step={1}
          value={row.minutes}
          onChange={(event) => onChange({ ...row, minutes: event.target.value })}
        />
      </label>
      {minutes.error}
      <WindowField
        id={fieldId(windowKey)}
        legend="Time"
        value={row.window}
        onChange={(value) => onChange({ ...row, window: value })}
        error={errors[windowKey]}
      />
      <button
        type="button"
        aria-label={`Remove session ${number}`}
        disabled={!canRemove}
        onClick={onRemove}
      >
        Remove
      </button>
    </fieldset>
  );
}
