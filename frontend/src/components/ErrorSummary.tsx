import { useEffect, useRef, type MouseEvent } from "react";

import { fieldId } from "../profile/errors";
import forms from "../styles/forms.module.css";

/** Moves focus to the field itself, or to the first control of a group. */
function focusField(event: MouseEvent, id: string) {
  // The link must not change the URL.
  event.preventDefault();
  const field = document.getElementById(id);
  if (!field) return;
  const target = field.matches("input, select, button")
    ? field
    : (field.querySelector<HTMLElement>("input[type=radio]:checked") ??
      field.querySelector<HTMLElement>("input:not(:disabled), select, button:not(:disabled)"));
  target?.focus();
}

interface ErrorSummaryProps {
  errors: {
    /** Problems that belong to no field on screen. */
    general: string[];
  };
  /** One link per field with a problem; `key` is what `fieldId` was given for the field. */
  items: { key: string; text: string }[];
}

/** What went wrong with the last save. Takes focus each time `errors` is a new object. */
export function ErrorSummary({ errors, items }: ErrorSummaryProps) {
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => ref.current?.focus(), [errors]);

  return (
    <div ref={ref} role="alert" tabIndex={-1} className={forms.error}>
      <p>
        {items.length > 0
          ? "Please check the highlighted answers."
          : "That didn't save. Please try again."}
      </p>
      {(items.length > 0 || errors.general.length > 0) && (
        <ul>
          {items.map(({ key, text }) => (
            <li key={key}>
              <a href={`#${fieldId(key)}`} onClick={(event) => focusField(event, fieldId(key))}>
                {text}
              </a>
            </li>
          ))}
          {errors.general.map((text) => (
            <li key={text}>{text}</li>
          ))}
        </ul>
      )}
    </div>
  );
}
