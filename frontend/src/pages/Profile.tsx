import { useState } from "react";

import type { Goal } from "../api/onboarding";
import { ActivitiesField } from "../components/ActivitiesField";
import { ChoiceGroup } from "../components/ChoiceGroup";
import { DayWindows } from "../components/DayWindows";
import { FallbackField, type FallbackChoice } from "../components/FallbackField";
import { TimeRangeInputs } from "../components/TimeRangeInputs";
import { WindowField } from "../components/WindowField";
import { GOALS, REALISTIC_MINUTES, WEEKDAYS } from "../profile/options";
import { browserTimeZone, timeZoneOptions } from "../profile/timeZones";
import { NO_WINDOW, type TimeRange, type WindowChoice } from "../profile/windows";
import forms from "../styles/forms.module.css";

export function Profile() {
  const [goal, setGoal] = useState<Goal | null>(null);
  const [activities, setActivities] = useState<string[]>([]);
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

  return (
    <main>
      <h1>Your profile</h1>
      <form autoComplete="off" onSubmit={(event) => event.preventDefault()}>
        <ChoiceGroup
          legend="Your main goal (optional)"
          type="radio"
          options={GOALS}
          selected={[goal]}
          onChange={setGoal}
        />
        <ActivitiesField selected={activities} onChange={changeActivities} />
        <ChoiceGroup
          legend="Days that suit you"
          type="checkbox"
          options={WEEKDAYS}
          selected={days}
          onChange={toggleDay}
        />
        <ChoiceGroup
          legend="On a busy day, how long can you realistically be active?"
          type="radio"
          required
          options={REALISTIC_MINUTES}
          selected={[minutes]}
          onChange={setMinutes}
        />
        <WindowField
          legend="When are you usually free?"
          value={defaultWindow}
          onChange={setDefaultWindow}
        />
        <DayWindows days={days} value={dayWindows} onChange={setDayWindows} />
        <FallbackField activities={activities} value={fallback} onChange={setFallback} />
        <label className={forms.stacked}>
          Time zone
          <select
            className={forms.control}
            value={timeZone}
            onChange={(event) => setTimeZone(event.target.value)}
          >
            {timeZoneOptions(detectedZone).map((zone) => (
              <option key={zone} value={zone}>
                {zone}
              </option>
            ))}
          </select>
        </label>
        <fieldset className={forms.group}>
          <legend>Quiet hours</legend>
          <p>No reminders during these hours. They can run past midnight.</p>
          <TimeRangeInputs value={quietHours} onChange={setQuietHours} />
        </fieldset>
      </form>
    </main>
  );
}
