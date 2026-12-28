/** A whole screen for data that is still loading, or that failed to load. */
export function LoadStatus({ failed, onRetry }: { failed: boolean; onRetry: () => void }) {
  if (!failed) {
    return (
      <main>
        <p role="status">Loading…</p>
      </main>
    );
  }
  return (
    <main>
      <p role="alert">We can't reach Momentum right now.</p>
      <button type="button" onClick={onRetry}>
        Try again
      </button>
    </main>
  );
}
