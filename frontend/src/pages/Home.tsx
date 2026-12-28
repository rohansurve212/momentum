import { useEffect, useEffectEvent, useState } from "react";

import { getMe } from "../api/auth";
import { ApiError } from "../api/client";
import { clearReadinessPause } from "../api/onboarding";
import { getCurrentPlan, type CurrentPlan } from "../api/plan";
import { LoadStatus } from "../components/LoadStatus";
import { formatDate } from "../plan/format";
import { activityLabel } from "../profile/labels";
import { stepFromError, useStep } from "../routes/steps";
import forms from "../styles/forms.module.css";

interface HomeData {
  sessions: CurrentPlan["sessions"];
  isPaused: boolean;
}

export function Home() {
  const { goToStep } = useStep();
  const [data, setData] = useState<HomeData | null>(null);
  const [loadFailed, setLoadFailed] = useState(false);
  const [attempt, setAttempt] = useState(0);
  // False once the server says there is no readiness pause left to clear.
  const [clearable, setClearable] = useState(true);
  const [confirmed, setConfirmed] = useState(false);
  const [pending, setPending] = useState(false);
  const [saveFailed, setSaveFailed] = useState(false);

  const onLoadError = useEffectEvent((error: unknown) => {
    const step = stepFromError(error);
    if (step) goToStep(step);
    else setLoadFailed(true);
  });

  useEffect(() => {
    let active = true;
    // The guard's copy of the user can predate the pause, so it is read again here.
    Promise.all([getMe(), getCurrentPlan()]).then(
      ([me, plan]) => {
        // `YYYY-MM-DD` sorts in date order.
        const sessions = [...plan.sessions].sort((a, b) => a.local_date.localeCompare(b.local_date));
        if (active) setData({ sessions, isPaused: me.is_paused });
      },
      (error: unknown) => {
        if (active) onLoadError(error);
      },
    );
    return () => {
      active = false;
    };
  }, [attempt]);

  function retry() {
    setLoadFailed(false);
    setAttempt((previous) => previous + 1);
  }

  if (!data) return <LoadStatus failed={loadFailed} onRetry={retry} />;
  const { sessions, isPaused } = data;

  async function clearPause() {
    setPending(true);
    setSaveFailed(false);
    try {
      const { paused } = await clearReadinessPause();
      setData({ sessions, isPaused: paused });
      // Still paused means the pause is one this screen cannot clear.
      setClearable(false);
    } catch (error) {
      if (error instanceof ApiError && error.code === "no_active_readiness_pause") {
        setClearable(false);
        // Another tab may have cleared it, so ask whether the user is still paused.
        await getMe().then(
          (me) => setData({ sessions, isPaused: me.is_paused }),
          () => undefined,
        );
      } else {
        const step = stepFromError(error);
        if (step) goToStep(step);
        else setSaveFailed(true);
      }
    }
    setPending(false);
  }

  return (
    <main>
      <h1>Momentum</h1>
      {isPaused && (
        <section>
          <p>Momentum won't suggest any activity until you confirm you're ready.</p>
          {clearable && (
            <>
              <label className={forms.choice}>
                <input
                  type="checkbox"
                  checked={confirmed}
                  onChange={(event) => setConfirmed(event.target.checked)}
                />
                I've checked with a health professional and I'm ready to be more active.
              </label>
              {saveFailed && (
                <p role="alert" className={forms.error}>
                  That didn't save. Please try again.
                </p>
              )}
              <button
                type="button"
                className={forms.primary}
                disabled={!confirmed || pending}
                onClick={() => void clearPause()}
              >
                Confirm
              </button>
            </>
          )}
        </section>
      )}
      <p>Your plan starts on {formatDate(sessions[0].local_date)}</p>
      <ul>
        {sessions.map((session) => (
          <li key={session.id}>
            {formatDate(session.local_date)}: {activityLabel(session.activity)},{" "}
            {session.planned_minutes} minutes, {session.window.start}–{session.window.end}
          </li>
        ))}
      </ul>
    </main>
  );
}
