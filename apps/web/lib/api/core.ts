export function getApiBaseUrl() {
  const url = process.env.NEXT_PUBLIC_API_BASE_URL?.trim().replace(/\/+$/, "");
  return url ? url.replace("//localhost", "//127.0.0.1") : "http://127.0.0.1:8000";
}

export const API_BASE_URL = getApiBaseUrl();

/** Every failed request becomes one of these, with a message that can be shown as is. */
export class ApiError extends Error {
  constructor(message: string, readonly status: number, readonly code?: string, readonly details?: Record<string, unknown>, readonly retryAfterMs?: number) {
    super(message);
    this.name = "ApiError";
  }
}

type TokenSource = (rejectedToken?: string) => Promise<string | null>;
let tokenSource: TokenSource | null = null;
/** Set by the sign-in provider; requests then carry the current access token. */
export function setTokenSource(source: TokenSource | null) {
  tokenSource = source;
}

let sessionEnded: (() => void) | null = null;
/** Called when the API no longer accepts the session, so the app can ask the person to sign in again. */
export function setSessionEnded(handler: (() => void) | null) {
  sessionEnded = handler;
}

const FALLBACK: Record<number, string> = {
  401: "Your session has ended. Sign in again to continue.",
  403: "You do not have access to this.",
  404: "This could not be found.",
  413: "This file is too large.",
  429: "You have reached a usage limit. Please try again later.",
  503: "The service is temporarily unavailable. Please try again in a moment.",
};

async function toError(response: Response): Promise<ApiError> {
  const payload = (await response.json().catch(() => null)) as { detail?: unknown } | null;
  const detail = payload?.detail;
  const fallback = FALLBACK[response.status] ?? "Something went wrong. Please try again.";
  const retryAfter = response.headers.get("Retry-After")?.trim();
  const delay = retryAfter ? (/^\d+$/.test(retryAfter) ? Number(retryAfter) * 1000 : Date.parse(retryAfter) - Date.now()) : NaN;
  const retryAfterMs = Number.isFinite(delay) ? Math.max(0, delay) : undefined;
  if (typeof detail === "string") return new ApiError(detail, response.status, undefined, undefined, retryAfterMs);
  if (Array.isArray(detail)) {
    const first = detail[0] as { msg?: string } | undefined;
    return new ApiError(first?.msg?.replace(/^Value error, /, "") ?? fallback, response.status, undefined, undefined, retryAfterMs);
  }
  if (detail && typeof detail === "object") {
    const fields = detail as { message?: string; error?: string } & Record<string, unknown>;
    return new ApiError(fields.message ?? fallback, response.status, fields.error, fields, retryAfterMs);
  }
  return new ApiError(fallback, response.status, undefined, undefined, retryAfterMs);
}

export async function apiFetch(path: string, init: RequestInit = {}): Promise<Response> {
  const headers = new Headers(init.headers);
  const source = tokenSource;
  const token = source ? await source() : null;
  if (token) headers.set("Authorization", `Bearer ${token}`);
  let response: Response;
  try {
    response = await fetch(`${API_BASE_URL}${path}`, { cache: "no-store", ...init, headers });
    if (response.status === 401 && source && token && source === tokenSource && !init.signal?.aborted) {
      const refreshed = await source(token);
      if (refreshed && refreshed !== token && source === tokenSource) {
        headers.set("Authorization", `Bearer ${refreshed}`);
        response = await fetch(`${API_BASE_URL}${path}`, { cache: "no-store", ...init, headers });
      }
    }
  } catch (error) {
    if (init.signal?.aborted) throw error;
    throw new ApiError("Swa.Neeti could not be reached. Check your connection and try again.", 0);
  }
  if (response.status === 401 && !init.signal?.aborted && source === tokenSource) sessionEnded?.();
  if (!response.ok) throw await toError(response);
  return response;
}

export async function apiJson<T>(path: string, init: RequestInit & { json?: unknown } = {}): Promise<T> {
  const { json, ...rest } = init;
  const headers = new Headers(rest.headers);
  if (json !== undefined) headers.set("Content-Type", "application/json");
  const response = await apiFetch(path, { ...rest, headers, body: json !== undefined ? JSON.stringify(json) : rest.body });
  return (response.status === 204 ? undefined : await response.json()) as T;
}

export function errorMessage(error: unknown, fallback = "Something went wrong. Please try again."): string {
  return error instanceof ApiError ? error.message : fallback;
}
