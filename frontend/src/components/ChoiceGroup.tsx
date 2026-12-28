import { useId } from "react";

import type { Option } from "../profile/options";
import forms from "../styles/forms.module.css";

interface ChoiceGroupProps<T> {
  legend: string;
  type: "radio" | "checkbox";
  options: Option<T>[];
  selected: T[];
  onChange: (value: T, checked: boolean) => void;
  /** Radios only: the browser then insists that one is picked. */
  required?: boolean;
  isDisabled?: (value: T) => boolean;
}

export function ChoiceGroup<T>({
  legend,
  type,
  options,
  selected,
  onChange,
  required,
  isDisabled,
}: ChoiceGroupProps<T>) {
  const name = useId();
  return (
    <fieldset className={forms.group}>
      <legend>{legend}</legend>
      {options.map((option) => (
        <label key={String(option.value)} className={forms.choice}>
          <input
            type={type}
            name={name}
            required={required}
            disabled={isDisabled?.(option.value)}
            checked={selected.includes(option.value)}
            onChange={(event) => onChange(option.value, event.target.checked)}
          />
          {option.label}
        </label>
      ))}
    </fieldset>
  );
}
