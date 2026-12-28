import { useEffect, useEffectEvent, useState, type FormEvent } from "react";

import { ApiError } from "../api/client";
import { confirmPlan, previewPlan, type PlanPreview as Preview } from "../api/plan";
import { ErrorSummary } from "../components/ErrorSummary";
import { LoadStatus } from "../components/LoadStatus";
import { SessionFields, type SessionRow } from "../components/SessionFields";
import { toPlanErrors, type PlanErrors } from "../plan/errors";
import { datesInRange } from "../plan/format";
import { toTimeRange, toWindowChoice } from "../profile/windows";
import { stepFromError, useStep } from "../routes/steps";
import forms from "../styles/forms.module.css";

const PLAN_STALE =
  "The date has changed, so we made a new plan. Your earlier changes weren't kept.";

interface Draft {
  range: Preview["range"];
  activities: string[];
  rows: SessionRow[];
}

function toDraft({ range, activities, sessions }: Preview): Draft {
  const rows = sessions.map((session, id) => ({
    id,
    local_date: session.local_date,
    activity: session.activity,
    minutes: String(session.planned_minutes),
    window: toWindowChoice(session.window),
  }));
  return { range, activities, rows };
}

export function PlanPreview() {
  const { goToStep } = useStep();
  // `null` while a preview is loading, or after it failed to load.
  const [draft, setDraft] = useState<Draft | null>(null);
  const [loadFailed, setLoadFailed] = useState(false);
  const [attempt, setAttempt] = useState(0);
  const [stale, setStale] = useState(false);
  const [failure, setFailure] = useState<PlanErrors | null>(null);
  const [pending, setPending] = useState(false);

  const onLoadError = useEffectEvent((error: unknown) => {
    const step = stepFromError(error);
    if (step) goToStep(step);
    else setLoadFailed(true);
  });

  useEffect(() => {
    let active = true;
    previewPlan().then(
      (preview) => {
        if (active) setDraft(toDraft(preview));
      },
      (error: unknown) => {
        if (active) onLoadError(error);
      },
    );
    return () => {
      active = false;
    };
  }, [attempt]);

  function loadAgain() {
    setDraft(null);
    setLoadFailed(false);
    setAttempt((previous) => previous + 1);
  }

  if (!draft) return <LoadStatus failed={loadFailed} onRetry={loadAgain} />;
  const { range, activities, rows } = draft;

  function setRows(next: SessionRow[]) {
    setDraft({ range, activities, rows: next });
  }

  function remove(id: number) {
    setRows(rows.filter((row) => row.id !== id));
    // Its messages number the sessions as they were.
    setFailure(null);
  }

  async function confirm(event: FormEvent) {
    event.preventDefault();
    setFailure(null);
    setStale(false);
    setPending(true);
    try {
      await confirmPlan(
        rows.map((row) => ({
          local_date: row.local_date,
          activity: row.activity,
          planned_minutes: Number(row.minutes),
          window: toTimeRange(row.window),
        })),
      );
      goToStep("complete");
      return;
    } catch (error) {
      const step = stepFromError(error);
      if (step) {
        goToStep(step);
        return;
      }
      if (error instanceof ApiError && error.code === "plan_stale") {
        setStale(true);
        loadAgain();
      } else {
        const fields = error instanceof ApiError ? (error.fields ?? []) : [];
        setFailure(
          toPlanErrors(
            fields,
            rows.map((row) => row.id),
          ),
        );
      }
    }
    setPending(false);
  }

  const dates = datesInRange(range);

  return (
    <main>
      <h1>Your plan</h1>
      {stale && (
        <p role="alert" className={forms.error}>
          {PLAN_STALE}
        </p>
      )}
      <p>Change anything that doesn't suit you, then confirm.</p>
      {failure && <ErrorSummary errors={failure} items={failure.items} />}
      <form autoComplete="off" onSubmit={(event) => void confirm(event)}>
        {rows.map((row, index) => (
          <SessionFields
            key={row.id}
            row={row}
            number={index + 1}
            dates={dates}
            activities={activities}
            errors={failure?.byField ?? {}}
            onChange={(next) => setRows(rows.map((other) => (other.id === next.id ? next : other)))}
            onRemove={() => remove(row.id)}
            canRemove={rows.length > 1}
          />
        ))}
        <button type="submit" className={forms.primary} disabled={pending}>
          Confirm plan
        </button>
      </form>
    </main>
  );
}
