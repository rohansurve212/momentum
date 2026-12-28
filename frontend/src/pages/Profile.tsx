import { useState } from "react";

import type { Goal } from "../api/onboarding";
import { ActivitiesField } from "../components/ActivitiesField";
import { ChoiceGroup } from "../components/ChoiceGroup";
import { GOALS, REALISTIC_MINUTES, WEEKDAYS } from "../profile/options";

export function Profile() {
  const [goal, setGoal] = useState<Goal | null>(null);
  const [activities, setActivities] = useState<string[]>([]);
  const [days, setDays] = useState<number[]>([]);
  const [minutes, setMinutes] = useState<number | null>(null);

  function toggleDay(day: number, checked: boolean) {
    setDays(checked ? [...days, day].sort() : days.filter((other) => other !== day));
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
        <ActivitiesField selected={activities} onChange={setActivities} />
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
      </form>
    </main>
  );
}
