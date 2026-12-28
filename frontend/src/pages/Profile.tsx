import { useId, useState, type FormEvent } from "react";

import { ApiError } from "../api/client";
import { putProfile, type Goal } from "../api/onboarding";
import { ActivitiesField } from "../components/ActivitiesField";
import { ChoiceGroup } from "../components/ChoiceGroup";
import { DayWindows } from "../components/DayWindows";
import { FallbackField, type FallbackChoice } from "../components/FallbackField";
import { FieldError } from "../components/FieldError";
import { TimeRangeInputs } from "../components/TimeRangeInputs";
import { WindowField } from "../components/WindowField";
import { NO_ERRORS, toProfileErrors, type ProfileErrors } from "../profile/errors";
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

const SAVE_FAILED = "That didn't save. Please try again.";
const CHECK_ANSWERS = "Please check the highlighted answers.";

export function Profile() {
  const { goToStep } = useStep();
  const timeZoneErrorId = useId();
  const quietErrorId = useId();
  const [errors, setErrors] = useState<ProfileErrors>(NO_ERRORS);
  const [message, setMessage] = useState<string | null>(null);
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

  function showErrors(next: ProfileErrors) {
    setErrors(next);
    setMessage(Object.keys(next.byField).length > 0 ? CHECK_ANSWERS : SAVE_FAILED);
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
      showErrors({ byField: missing, general: [] });
      return;
    }
    // The browser's own `required` check covers this one.
    if (minutes === null) return;

    setErrors(NO_ERRORS);
    setMessage(null);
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
      if (error instanceof ApiError && error.fields?.length) {
        showErrors(toProfileErrors(error.fields, activities, days));
      } else {
        setMessage(SAVE_FAILED);
      }
    }
    setPending(false);
  }

  return (
    <main>
      <h1>Your profile</h1>
      {errors.general.length > 0 && (
        <div role="alert" className={forms.error}>
          {errors.general.map((text) => (
            <p key={text}>{text}</p>
          ))}
        </div>
      )}
      <form autoComplete="off" onSubmit={(event) => void save(event)}>
        <ChoiceGroup
          legend="Your main goal (optional)"
          type="radio"
          options={GOALS}
          selected={[goal]}
          onChange={setGoal}
          error={errors.byField.goal}
        />
        <ActivitiesField
          selected={activities}
          onChange={changeActivities}
          errors={errors.byField}
          draft={draft}
          onDraftChange={setDraft}
        />
        <ChoiceGroup
          legend="Days that suit you"
          type="checkbox"
          options={WEEKDAYS}
          selected={days}
          onChange={toggleDay}
          error={errors.byField.preferred_days}
        />
        <ChoiceGroup
          legend="On a busy day, how long can you realistically be active?"
          type="radio"
          required
          options={REALISTIC_MINUTES}
          selected={[minutes]}
          onChange={setMinutes}
          error={errors.byField.realistic_minutes}
        />
        <WindowField
          legend="When are you usually free?"
          value={defaultWindow}
          onChange={setDefaultWindow}
          error={errors.byField.default_window}
        />
        <DayWindows
          days={days}
          value={dayWindows}
          onChange={setDayWindows}
          errors={errors.byField}
        />
        <FallbackField
          activities={activities}
          value={fallback}
          onChange={setFallback}
          activityError={errors.byField.fallback_activity}
          minutesError={errors.byField.fallback_minutes}
        />
        <label className={forms.stacked}>
          Time zone
          <select
            className={forms.control}
            value={timeZone}
            aria-invalid={errors.byField.timezone ? true : undefined}
            aria-describedby={errors.byField.timezone ? timeZoneErrorId : undefined}
            onChange={(event) => setTimeZone(event.target.value)}
          >
            {timeZoneOptions(detectedZone).map((zone) => (
              <option key={zone} value={zone}>
                {zone}
              </option>
            ))}
          </select>
        </label>
        <FieldError id={timeZoneErrorId} message={errors.byField.timezone} />
        <fieldset
          className={forms.group}
          aria-describedby={errors.byField.quiet_hours ? quietErrorId : undefined}
        >
          <legend>Quiet hours</legend>
          <FieldError id={quietErrorId} message={errors.byField.quiet_hours} />
          <p>No reminders during these hours. They can run past midnight.</p>
          <TimeRangeInputs value={quietHours} onChange={setQuietHours} />
        </fieldset>
        {message && (
          <p role="alert" className={forms.error}>
            {message}
          </p>
        )}
        <button type="submit" className={forms.primary} disabled={pending}>
          Save and continue
        </button>
      </form>
    </main>
  );
}
