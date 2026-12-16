import { useEffect, useState } from "react";

import { fetchHealth, type HealthResponse } from "../api/health";

export function HomePage() {
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [error, setError] = useState(false);

  useEffect(() => {
    fetchHealth()
      .then(setHealth)
      .catch(() => setError(true));
  }, []);

  return (
    <main>
      <h1>Momentum is running</h1>
      {error && <p>Could not reach the API</p>}
      {!error && health && <p>Database: {health.db}</p>}
    </main>
  );
}
