import { activityLabel } from "../profile/labels";
import forms from "../styles/forms.module.css";

export interface FallbackChoice {
  activity: string;
  /** As typed. */
  minutes: string;
}

interface FallbackFieldProps {
  activities: string[];
  value: FallbackChoice;
  onChange: (value: FallbackChoice) => void;
}

export function FallbackField({ activities, value, onChange }: FallbackFieldProps) {
  // Walking is always allowed as plan B, chosen or not.
  const options = activities.includes("walking") ? activities : ["walking", ...activities];
  return (
    <fieldset className={forms.group}>
      <legend>Your plan B when time is short</legend>
      <label className={forms.stacked}>
        Activity
        <select
          className={forms.control}
          value={value.activity}
          onChange={(event) => onChange({ ...value, activity: event.target.value })}
        >
          {options.map((activity) => (
            <option key={activity} value={activity}>
              {activityLabel(activity)}
            </option>
          ))}
        </select>
      </label>
      <label className={forms.stacked}>
        Minutes
        <input
          type="number"
          required
          min={5}
          max={30}
          step={1}
          className={forms.control}
          value={value.minutes}
          onChange={(event) => onChange({ ...value, minutes: event.target.value })}
        />
      </label>
    </fieldset>
  );
}
