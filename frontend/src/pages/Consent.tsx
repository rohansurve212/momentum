import { useEffect, useState } from "react";
import Markdown from "react-markdown";

import { ApiError } from "../api/client";
import { getConsent, postConsent, type ConsentText } from "../api/onboarding";
import { LoadStatus } from "../components/LoadStatus";
import { stepFromError, useStep } from "../routes/steps";
import forms from "../styles/forms.module.css";
import styles from "./Consent.module.css";

const TEXT_CHANGED = "This text has changed. Please read it again, then select I agree.";
const SAVE_FAILED = "That didn't save. Please try again.";

export function Consent() {
  const { goToStep } = useStep();
  const [consent, setConsent] = useState<ConsentText | null>(null);
  const [loadFailed, setLoadFailed] = useState(false);
  const [attempt, setAttempt] = useState(0);
  const [pending, setPending] = useState(false);
  const [message, setMessage] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    getConsent().then(
      (text) => {
        if (active) setConsent(text);
      },
      () => {
        if (active) setLoadFailed(true);
      },
    );
    return () => {
      active = false;
    };
  }, [attempt]);

  function reload() {
    setConsent(null);
    setLoadFailed(false);
    setAttempt((previous) => previous + 1);
  }

  async function agree(version: string) {
    setPending(true);
    setMessage(null);
    try {
      const response = await postConsent(version);
      goToStep(response.onboarding_step);
      return;
    } catch (error) {
      const step = stepFromError(error);
      if (step) {
        goToStep(step);
        return;
      }
      if (error instanceof ApiError && error.code === "consent_version_mismatch") {
        setMessage(TEXT_CHANGED);
        reload();
      } else {
        setMessage(SAVE_FAILED);
      }
    }
    setPending(false);
  }

  if (!consent) return <LoadStatus failed={loadFailed} onRetry={reload} />;

  return (
    <main>
      {message && (
        <p role="alert" className={forms.error}>
          {message}
        </p>
      )}
      <div className={styles.text}>
        {/* No plugins, and raw HTML in the file is dropped. */}
        <Markdown skipHtml>{consent.text_markdown}</Markdown>
      </div>
      <button
        type="button"
        className={forms.primary}
        disabled={pending}
        onClick={() => void agree(consent.version)}
      >
        I agree
      </button>
    </main>
  );
}
