import { WINDOW_PRESETS } from "../profile/options";
import type { WindowChoice } from "../profile/windows";
import { ChoiceGroup } from "./ChoiceGroup";
import { TimeRangeInputs } from "./TimeRangeInputs";

interface WindowFieldProps {
  id: string;
  legend: string;
  value: WindowChoice;
  onChange: (value: WindowChoice) => void;
  error?: string;
}

export function WindowField({ id, legend, value, onChange, error }: WindowFieldProps) {
  return (
    <ChoiceGroup
      id={id}
      legend={legend}
      error={error}
      type="radio"
      required
      options={WINDOW_PRESETS}
      selected={[value.preset]}
      onChange={(preset) => onChange({ ...value, preset })}
    >
      {value.preset === "custom" && (
        <TimeRangeInputs value={value} onChange={(range) => onChange({ ...value, ...range })} />
      )}
    </ChoiceGroup>
  );
}
