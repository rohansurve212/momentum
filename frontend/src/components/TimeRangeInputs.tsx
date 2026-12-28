import { toHHMM, type TimeRange } from "../profile/windows";
import forms from "../styles/forms.module.css";

interface TimeRangeInputsProps {
  value: TimeRange;
  onChange: (value: TimeRange) => void;
}

export function TimeRangeInputs({ value, onChange }: TimeRangeInputsProps) {
  return (
    <div className={forms.inline}>
      {(["start", "end"] as const).map((edge) => (
        <label key={edge}>
          {edge === "start" ? "Start" : "End"}
          <input
            type="time"
            required
            className={forms.control}
            value={value[edge]}
            onChange={(event) => onChange({ ...value, [edge]: toHHMM(event.target.value) })}
          />
        </label>
      ))}
    </div>
  );
}
