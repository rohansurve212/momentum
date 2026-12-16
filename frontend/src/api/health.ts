export interface HealthResponse {
  status: string;
  db: string;
}

export async function fetchHealth(): Promise<HealthResponse> {
  const response = await fetch("/api/health");
  return (await response.json()) as HealthResponse;
}
