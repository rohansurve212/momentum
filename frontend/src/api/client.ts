export interface FieldError {
  loc: (string | number)[];
  msg: string;
}

interface ErrorBody {
  error?: { code?: string; current_step?: string; fields?: FieldError[] };
}

export class ApiError extends Error {
  constructor(
    readonly status: number,
    readonly code: string,
    readonly currentStep?: string,
    readonly fields?: FieldError[],
  ) {
    super(`API request failed: ${status} ${code}`);
    this.name = "ApiError";
  }
}

let onUnauthorized = (): void => window.location.assign("/sign-in");

/** Replaces what happens on a 401. Returns a function that restores the previous handler. */
export function setUnauthorizedHandler(handler: () => void): () => void {
  const previous = onUnauthorized;
  onUnauthorized = handler;
  return () => {
    onUnauthorized = previous;
  };
}

async function toApiError(response: Response): Promise<ApiError> {
  // A proxy or crashed server can answer with something other than the error shape.
  const body = (await response.json().catch(() => null)) as ErrorBody | null;
  const error = body?.error;
  return new ApiError(
    response.status,
    error?.code ?? "unknown_error",
    error?.current_step,
    error?.fields,
  );
}

export async function apiRequest<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers);
  headers.set("X-Requested-With", "momentum");
  if (typeof init.body === "string" && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }

  let response: Response;
  try {
    response = await fetch(path, { ...init, headers, credentials: "same-origin" });
  } catch {
    throw new ApiError(0, "network_error");
  }

  if (response.status === 401) onUnauthorized();
  if (!response.ok) throw await toApiError(response);
  if (response.status === 204) return undefined as T;

  try {
    return (await response.json()) as T;
  } catch {
    throw new ApiError(response.status, "invalid_response");
  }
}
