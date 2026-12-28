import { useId, type ReactNode } from "react";

import type { Option } from "../profile/options";
import forms from "../styles/forms.module.css";
import { FieldError } from "./FieldError";

interface ChoiceGroupProps<T> {
  id?: string;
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
  error?: string;
}

export function ChoiceGroup<T>({
  id,
  legend,
  type,
  options,
  selected,
  onChange,
  required,
  isDisabled,
  children,
  error,
}: ChoiceGroupProps<T>) {
  const name = useId();
  const errorId = useId();
  return (
    <fieldset id={id} className={forms.group} aria-describedby={error ? errorId : undefined}>
      <legend>{legend}</legend>
      <FieldError id={errorId} message={error} />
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
