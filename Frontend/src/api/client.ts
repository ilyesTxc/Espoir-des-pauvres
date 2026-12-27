/** The only place that talks to the server: cookies, CSRF token and the one error shape. */

export class ApiError extends Error {
  constructor(
    readonly status: number,
    message: string,
    readonly fields: Record<string, string[]> = {},
  ) {
    super(message);
  }
}

export const UNREACHABLE = "The server cannot be reached. Check your connection and try again.";

/** Fired when the server says the member is no longer logged in (session of one hour). */
export const SESSION_ENDED = "session-ended";

interface Options {
  method?: "GET" | "POST" | "PUT" | "DELETE";
  body?: unknown;
  /** Makes a second send of the same form be refused by the server. */
  submissionKey?: string;
}

function csrfToken(): string {
  // Read at each request: Django changes the token at login.
  return /(?:^|; )csrftoken=([^;]+)/.exec(document.cookie)?.[1] ?? "";
}

async function send(path: string, init: RequestInit): Promise<Response> {
  try {
    return await fetch(new URL(`/api/${path}`, window.location.origin), {
      credentials: "same-origin",
      ...init,
    });
  } catch {
    throw new ApiError(0, UNREACHABLE);
  }
}

export async function api<T>(path: string, options: Options = {}): Promise<T> {
  const method = options.method ?? "GET";
  const headers: Record<string, string> = { Accept: "application/json" };
  if (method !== "GET") {
    if (!csrfToken()) await send("csrf/", {});
    headers["X-CSRFToken"] = csrfToken();
    headers["Content-Type"] = "application/json";
    if (options.submissionKey) headers["X-Submission-Key"] = options.submissionKey;
  }
  const response = await send(path, {
    method,
    headers,
    body: options.body === undefined ? undefined : JSON.stringify(options.body),
  });
  const data = await response.json().catch(() => null);
  if (response.ok && data !== null) return data as T;
  if (response.status === 401 && path !== "login/") {
    window.dispatchEvent(new Event(SESSION_ENDED));
  }
  // No JSON: a proxy or a server that is down answered instead of the API.
  throw new ApiError(response.status, data?.error ?? UNREACHABLE, data?.fields ?? {});
}

export function newSubmissionKey(): string {
  // crypto.randomUUID needs HTTPS; getRandomValues also works on an intranet over HTTP.
  return Array.from(crypto.getRandomValues(new Uint8Array(16)), (byte) =>
    byte.toString(16).padStart(2, "0"),
  ).join("");
}
