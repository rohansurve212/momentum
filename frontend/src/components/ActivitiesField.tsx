import { useId, useState, type KeyboardEvent } from "react";

import { fieldId } from "../profile/errors";
import { activityLabel, builtInFor, cleanLabel, foldCase } from "../profile/labels";
import { ACTIVITIES, MAX_ACTIVITIES } from "../profile/options";
import forms from "../styles/forms.module.css";
import { ChoiceGroup } from "./ChoiceGroup";
import { FieldError } from "./FieldError";

interface ActivitiesFieldProps {
  /** Built-in keys and custom labels, in the order the plan rotates through them. */
  selected: string[];
  onChange: (selected: string[]) => void;
  errors: Partial<Record<string, string>>;
  /** Text in "Add your own" that has not been added yet. */
  draft: string;
  onDraftChange: (draft: string) => void;
}

export function ActivitiesField({
  selected,
  onChange,
  errors,
  draft,
  onDraftChange,
}: ActivitiesFieldProps) {
  const inputId = fieldId("custom_activity");
  const errorId = useId();
  const [notice, setNotice] = useState("");
  const full = selected.length >= MAX_ACTIVITIES;
  // Gone as soon as the box is emptied, by adding or clearing.
  const draftError = draft ? errors.custom_activity : undefined;

  function remove(activity: string) {
    onChange(selected.filter((item) => item !== activity));
    setNotice("");
  }

  function add() {
    const label = cleanLabel(draft);
    if (!label) return;
    const builtIn = builtInFor(label);
    const activity = builtIn ?? label;
    const existing = selected.find((item) => foldCase(item) === foldCase(activity));
    if (existing) {
      setNotice(`${activityLabel(existing)} is already chosen.`);
    } else if (!full) {
      onChange([...selected, activity]);
      setNotice(builtIn ? `${activityLabel(builtIn)} is in the list, so we selected it.` : "");
    } else {
      return;
    }
    onDraftChange("");
  }

  function addOnEnter(event: KeyboardEvent) {
    // Enter would otherwise submit the whole profile.
    if (event.key !== "Enter") return;
    event.preventDefault();
    add();
  }

  return (
    <>
      <ChoiceGroup
        id={fieldId("activities")}
        legend="Activities"
        type="checkbox"
        options={ACTIVITIES}
        error={errors.activities}
        selected={selected}
        isDisabled={(value) => full && !selected.includes(value)}
        onChange={(value, checked) => {
          if (checked) onChange([...selected, value]);
          else remove(value);
        }}
      />
      <label htmlFor={inputId}>Add your own</label>
      <div className={forms.inline}>
        <input
          id={inputId}
          type="text"
          className={forms.control}
          value={draft}
          onChange={(event) => onDraftChange(event.target.value)}
          onKeyDown={addOnEnter}
          aria-invalid={draftError ? true : undefined}
          aria-describedby={draftError ? `${errorId}-draft` : undefined}
        />
        <button type="button" disabled={full} onClick={add}>
          Add
        </button>
      </div>
      <FieldError id={`${errorId}-draft`} message={draftError} />
      <p role="status">{notice}</p>
      {full && <p>You can choose up to {MAX_ACTIVITIES} activities.</p>}
      {selected.length > 0 && (
        <>
          <p>Your plan takes these in turn:</p>
          <ol aria-label="Chosen activities">
            {selected.map((activity, index) => (
              <li key={activity}>
                <span className={forms.inline}>
                  {activityLabel(activity)}
                  <button
                    id={fieldId(`activity:${activity}`)}
                    type="button"
                    aria-label={`Remove ${activityLabel(activity)}`}
                    aria-describedby={
                      errors[`activity:${activity}`] ? `${errorId}-${index}` : undefined
                    }
                    onClick={() => remove(activity)}
                  >
                    Remove
                  </button>
                </span>
                <FieldError id={`${errorId}-${index}`} message={errors[`activity:${activity}`]} />
              </li>
            ))}
          </ol>
        </>
      )}
    </>
  );
}
