import { useState, type FormEvent } from "react";

import { ApiError } from "../api/client";
import { clearReadinessPause, postReadiness } from "../api/onboarding";
import { stepFromError, useStep } from "../routes/steps";
import forms from "../styles/forms.module.css";
import styles from "./Readiness.module.css";

const QUESTIONS = [
  "Has a doctor or other health professional told you to limit or avoid physical activity?",
  "Do you get chest pain, feel faint, or get unusually short of breath when you're active?",
  "Are you recovering from an injury, surgery or illness that affects how you move?",
  "Is there any other reason you're unsure whether it's safe for you to be more active?",
];
const SAVE_FAILED = "That didn't save. Please try again.";

// Health answers stay in component state: never in storage, the URL or the console.
type Answers = (boolean | null)[];

const unanswered = (): Answers => QUESTIONS.map(() => null);

export function Readiness() {
  const { goToStep } = useStep();
  const [answers, setAnswers] = useState<Answers>(unanswered);
  const [paused, setPaused] = useState(false);
  const [confirmed, setConfirmed] = useState(false);
  const [pending, setPending] = useState(false);
  const [failed, setFailed] = useState(false);

  function handleError(error: unknown) {
    const step = stepFromError(error);
    if (step) {
      goToStep(step);
      return;
    }
    setFailed(true);
    setPending(false);
  }

  async function submit(event: FormEvent) {
    event.preventDefault();
    const given = answers.filter((answer) => answer !== null);
    if (given.length !== QUESTIONS.length) return;
    setPending(true);
    setFailed(false);
    try {
      const response = await postReadiness(given);
      setAnswers(unanswered());
      if (response.paused) {
        // Stay here, so the message is read before moving on.
        setPaused(true);
        setPending(false);
      } else {
        goToStep(response.onboarding_step);
      }
    } catch (error) {
      handleError(error);
    }
  }

  async function continueWhilePaused() {
    setPending(true);
    setFailed(false);
    if (confirmed) {
      try {
        await clearReadinessPause();
      } catch (error) {
        // No pause left to clear (another tab cleared it): carry on.
        if (!(error instanceof ApiError && error.code === "no_active_readiness_pause")) {
          handleError(error);
          return;
        }
      }
    }
    goToStep("profile");
  }

  const failure = failed && (
    <p role="alert" className={forms.error}>
      {SAVE_FAILED}
    </p>
  );

  if (paused) {
    return (
      <main>
        <h1>Readiness check</h1>
        <p>
          Please check with a health professional before becoming more active. You can still set up
          your profile and plan; Momentum won't suggest any activity until you confirm you're ready.
        </p>
        <label className={styles.confirm}>
          <input
            type="checkbox"
            checked={confirmed}
            onChange={(event) => setConfirmed(event.target.checked)}
          />
          I've checked with a health professional and I'm ready to be more active.
        </label>
        {failure}
        <button
          type="button"
          className={forms.primary}
          disabled={pending}
          onClick={() => void continueWhilePaused()}
        >
          Continue
        </button>
      </main>
    );
  }

  return (
    <main>
      <h1>Readiness check</h1>
      <p>
        These questions help us avoid suggesting activity when it may not be right for you. They
        aren't a medical assessment, and your answers aren't stored, only whether suggestions are
        paused.
      </p>
      <form autoComplete="off" onSubmit={(event) => void submit(event)}>
        {QUESTIONS.map((question, index) => (
          <fieldset key={question} className={styles.question}>
            <legend>{question}</legend>
            {[true, false].map((value) => (
              <label key={String(value)} className={styles.choice}>
                <input
                  type="radio"
                  name={`question-${index}`}
                  required
                  checked={answers[index] === value}
                  onChange={() => setAnswers(answers.map((a, i) => (i === index ? value : a)))}
                />
                {value ? "Yes" : "No"}
              </label>
            ))}
          </fieldset>
        ))}
        {failure}
        <button type="submit" className={forms.primary} disabled={pending}>
          Continue
        </button>
      </form>
    </main>
  );
}
