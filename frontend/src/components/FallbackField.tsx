import { useId } from "react";

import { fieldId } from "../profile/errors";
import { activityLabel } from "../profile/labels";
import forms from "../styles/forms.module.css";
import { FieldError } from "./FieldError";

export interface FallbackChoice {
  activity: string;
  /** As typed. */
  minutes: string;
}

interface FallbackFieldProps {
  activities: string[];
  value: FallbackChoice;
  onChange: (value: FallbackChoice) => void;
  activityError?: string;
  minutesError?: string;
}

export function FallbackField({
  activities,
  value,
  onChange,
  activityError,
  minutesError,
}: FallbackFieldProps) {
  const activityErrorId = useId();
  const minutesErrorId = useId();
  // Walking is always allowed as plan B, chosen or not.
  const options = activities.includes("walking") ? activities : ["walking", ...activities];
  return (
    <fieldset className={forms.group}>
      <legend>Your plan B when time is short</legend>
      <label className={forms.stacked}>
        Activity
        <select
          id={fieldId("fallback_activity")}
          className={forms.control}
          value={value.activity}
          aria-invalid={activityError ? true : undefined}
          aria-describedby={activityError ? activityErrorId : undefined}
          onChange={(event) => onChange({ ...value, activity: event.target.value })}
        >
          {options.map((activity) => (
            <option key={activity} value={activity}>
              {activityLabel(activity)}
            </option>
          ))}
        </select>
      </label>
      <FieldError id={activityErrorId} message={activityError} />
      <label className={forms.stacked}>
        Minutes
        <input
          id={fieldId("fallback_minutes")}
          type="number"
          required
          min={5}
          max={30}
          step={1}
          className={forms.control}
          value={value.minutes}
          aria-invalid={minutesError ? true : undefined}
          aria-describedby={minutesError ? minutesErrorId : undefined}
          onChange={(event) => onChange({ ...value, minutes: event.target.value })}
        />
      </label>
      <FieldError id={minutesErrorId} message={minutesError} />
    </fieldset>
  );
}
