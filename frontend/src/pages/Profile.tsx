import { useId, useState, type FormEvent } from "react";

import { ApiError } from "../api/client";
import { putProfile, type Goal } from "../api/onboarding";
import { ActivitiesField } from "../components/ActivitiesField";
import { ChoiceGroup } from "../components/ChoiceGroup";
import { DayWindows } from "../components/DayWindows";
import { ErrorSummary } from "../components/ErrorSummary";
import { FallbackField, type FallbackChoice } from "../components/FallbackField";
import { FieldError } from "../components/FieldError";
import { TimeRangeInputs } from "../components/TimeRangeInputs";
import { WindowField } from "../components/WindowField";
import {
  fieldId,
  summaryItems,
  toProfileErrors,
  type ProfileErrors,
} from "../profile/errors";
import { GOALS, REALISTIC_MINUTES, WEEKDAYS } from "../profile/options";
import { browserTimeZone, timeZoneOptions } from "../profile/timeZones";
import {
  NO_WINDOW,
  toTimeRange,
  type TimeRange,
  type WindowChoice,
} from "../profile/windows";
import { stepFromError, useStep } from "../routes/steps";
import forms from "../styles/forms.module.css";

export function Profile() {
  const { goToStep } = useStep();
  const timeZoneErrorId = useId();
  const quietErrorId = useId();
  // What went wrong with the last save, if it failed.
  const [failure, setFailure] = useState<ProfileErrors | null>(null);
  const [pending, setPending] = useState(false);
  const [goal, setGoal] = useState<Goal | null>(null);
  const [activities, setActivities] = useState<string[]>([]);
  const [draft, setDraft] = useState("");
  const [days, setDays] = useState<number[]>([]);
  const [minutes, setMinutes] = useState<number | null>(null);
  const [defaultWindow, setDefaultWindow] = useState<WindowChoice>(NO_WINDOW);
  const [dayWindows, setDayWindows] = useState<Record<number, WindowChoice>>({});
  const [fallback, setFallback] = useState<FallbackChoice>({ activity: "walking", minutes: "10" });

  const [detectedZone] = useState(browserTimeZone);
  const [timeZone, setTimeZone] = useState(detectedZone);
  const [quietHours, setQuietHours] = useState<TimeRange>({ start: "21:00", end: "07:00" });

  function changeActivities(next: string[]) {
    setActivities(next);
    if (!next.includes(fallback.activity)) setFallback({ ...fallback, activity: "walking" });
  }

  function toggleDay(day: number, checked: boolean) {
    setDays(checked ? [...days, day].sort() : days.filter((other) => other !== day));
    if (!checked) {
      const kept = { ...dayWindows };
      delete kept[day];
      setDayWindows(kept);
    }
  }

  async function save(event: FormEvent) {
    event.preventDefault();
    // The browser cannot check these, so they are checked here.
    const missing: ProfileErrors["byField"] = {};
    if (activities.length === 0) missing.activities = "Choose at least one activity";
    // Saving now would silently drop what was typed.
    if (draft.trim()) {
      missing.custom_activity = "Select Add to include this activity, or clear the box.";
    }
    if (days.length === 0) missing.preferred_days = "Choose at least one day";
    if (Object.keys(missing).length > 0) {
      setFailure({ byField: missing, general: [] });
      return;
    }
    // The browser's own `required` check covers this one.
    if (minutes === null) return;

    setFailure(null);
    setPending(true);
    try {
      const response = await putProfile({
        goal,
        activities,
        preferred_days: days,
        default_window: toTimeRange(defaultWindow),
        day_windows: Object.fromEntries(
          Object.entries(dayWindows).map(([day, choice]) => [day, toTimeRange(choice)]),
        ),
        realistic_minutes: minutes,
        fallback: { activity: fallback.activity, minutes: Number(fallback.minutes) },
        timezone: timeZone,
        quiet_hours: quietHours,
      });
      goToStep(response.onboarding_step);
      return;
    } catch (error) {
      const step = stepFromError(error);
      if (step) {
        goToStep(step);
        return;
      }
      const fields = error instanceof ApiError ? (error.fields ?? []) : [];
      setFailure(toProfileErrors(fields, activities, days));
    }
    setPending(false);
  }

  const byField = failure?.byField ?? {};

  return (
    <main>
      <h1>Your profile</h1>
      {failure && <ErrorSummary errors={failure} items={summaryItems(failure.byField)} />}
      <form autoComplete="off" onSubmit={(event) => void save(event)}>
        <ChoiceGroup
          id={fieldId("goal")}
          legend="Your main goal (optional)"
          type="radio"
          options={GOALS}
          selected={[goal]}
          onChange={setGoal}
          error={byField.goal}
        />
        <ActivitiesField
          selected={activities}
          onChange={changeActivities}
          errors={byField}
          draft={draft}
          onDraftChange={setDraft}
        />
        <ChoiceGroup
          id={fieldId("preferred_days")}
          legend="Days that suit you"
          type="checkbox"
          options={WEEKDAYS}
          selected={days}
          onChange={toggleDay}
          error={byField.preferred_days}
        />
        <ChoiceGroup
          id={fieldId("realistic_minutes")}
          legend="On a busy day, how long can you realistically be active?"
          type="radio"
          required
          options={REALISTIC_MINUTES}
          selected={[minutes]}
          onChange={setMinutes}
          error={byField.realistic_minutes}
        />
        <WindowField
          id={fieldId("default_window")}
          legend="When are you usually free?"
          value={defaultWindow}
          onChange={setDefaultWindow}
          error={byField.default_window}
        />
        <DayWindows
          days={days}
          value={dayWindows}
          onChange={setDayWindows}
          errors={byField}
        />
        <FallbackField
          activities={activities}
          value={fallback}
          onChange={setFallback}
          activityError={byField.fallback_activity}
          minutesError={byField.fallback_minutes}
        />
        <label className={forms.stacked}>
          Time zone
          <select
            id={fieldId("timezone")}
            className={forms.control}
            value={timeZone}
            aria-invalid={byField.timezone ? true : undefined}
            aria-describedby={byField.timezone ? timeZoneErrorId : undefined}
            onChange={(event) => setTimeZone(event.target.value)}
          >
            {timeZoneOptions(detectedZone).map((zone) => (
              <option key={zone} value={zone}>
                {zone}
              </option>
            ))}
          </select>
        </label>
        <FieldError id={timeZoneErrorId} message={byField.timezone} />
        <fieldset
          id={fieldId("quiet_hours")}
          className={forms.group}
          aria-describedby={byField.quiet_hours ? quietErrorId : undefined}
        >
          <legend>Quiet hours</legend>
          <FieldError id={quietErrorId} message={byField.quiet_hours} />
          <p>No reminders during these hours. They can run past midnight.</p>
          <TimeRangeInputs value={quietHours} onChange={setQuietHours} />
        </fieldset>
        <button type="submit" className={forms.primary} disabled={pending}>
          Save and continue
        </button>
      </form>
    </main>
  );
}
