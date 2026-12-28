import { useId, type ReactNode } from "react";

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
  /** Extra inputs that belong to the group. */
  children?: ReactNode;
}

export function ChoiceGroup<T>({
  legend,
  type,
  options,
  selected,
  onChange,
  required,
  isDisabled,
  children,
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
      {children}
    </fieldset>
  );
}
