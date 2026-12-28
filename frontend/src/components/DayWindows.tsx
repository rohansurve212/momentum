import { fieldId } from "../profile/errors";
import { WEEKDAYS } from "../profile/options";
import { NO_WINDOW, type WindowChoice } from "../profile/windows";
import forms from "../styles/forms.module.css";
import { WindowField } from "./WindowField";

interface DayWindowsProps {
  days: number[];
  /** Keyed by weekday; only the days that differ from the usual time. */
  value: Record<number, WindowChoice>;
  onChange: (value: Record<number, WindowChoice>) => void;
  errors: Partial<Record<string, string>>;
}

export function DayWindows({ days, value, onChange, errors }: DayWindowsProps) {
  function toggle(day: number, checked: boolean) {
    const next = { ...value };
    if (checked) next[day] = NO_WINDOW;
    else delete next[day];
    onChange(next);
  }

  return days.map((day) => {
    const name = WEEKDAYS[day].label;
    return (
      <div key={day}>
        <label className={forms.choice}>
          <input
            type="checkbox"
            checked={day in value}
            onChange={(event) => toggle(day, event.target.checked)}
          />
          Use a different time on {name}
        </label>
        {day in value && (
          <WindowField
            id={fieldId(`day_windows.${day}`)}
            legend={`Time on ${name}`}
            value={value[day]}
            error={errors[`day_windows.${day}`]}
            onChange={(choice) => onChange({ ...value, [day]: choice })}
          />
        )}
      </div>
    );
  });
}
