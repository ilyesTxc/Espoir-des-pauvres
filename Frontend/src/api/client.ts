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

/** Fired after each request: whether the API could be reached. */
export const SERVER_REACHABLE = "server-reachable";

const reachable = (yes: boolean) => window.dispatchEvent(new CustomEvent(SERVER_REACHABLE, { detail: yes }));

interface Options {
  method?: "GET" | "POST" | "PUT" | "DELETE";
  body?: unknown;
  /** A read the page makes by itself: it does not keep the session alive. */
  background?: boolean;
  /** Makes a second send of the same form be refused by the server. */
  submissionKey?: string;
}

function csrfToken(): string {
  // Read at each request: Django changes the token at login.
  return /(?:^|; )csrftoken=([^;]+)/.exec(document.cookie)?.[1] ?? "";
}

async function send(path: string, init: RequestInit): Promise<Response> {
  let response: Response;
  try {
    response = await fetch(new URL(`/api/${path}`, window.location.origin), {
      credentials: "same-origin",
      ...init,
    });
  } catch {
    reachable(false);
    throw new ApiError(0, UNREACHABLE);
  }
  // 502 to 504: a proxy answering for a server that is down.
  reachable(response.status < 502 || response.status > 504);
  return response;
}

/** The error of a refused answer; a session that ended is announced to the whole application. */
async function refusal(response: Response, path: string): Promise<ApiError> {
  const data = await response.json().catch(() => null);
  if (response.status === 401 && path !== "login/") {
    window.dispatchEvent(new Event(SESSION_ENDED));
  }
  // No JSON: a proxy or a server that is down answered instead of the API.
  return new ApiError(response.status, data?.error ?? UNREACHABLE, data?.fields ?? {});
}

/** Saves a file of the API (PDF, backup); an error answer is raised, never saved as the file. */
export async function download(path: string): Promise<void> {
  const response = await send(path, {});
  if (!response.ok) throw await refusal(response, path);
  const name = /filename="?([^";]+)"?/.exec(response.headers.get("Content-Disposition") ?? "")?.[1];
  const link = document.createElement("a");
  link.href = URL.createObjectURL(await response.blob());
  link.download = name ?? "document";
  link.click();
  URL.revokeObjectURL(link.href);
}

export async function api<T>(path: string, options: Options = {}): Promise<T> {
  const method = options.method ?? "GET";
  const headers: Record<string, string> = { Accept: "application/json" };
  if (options.background) headers["X-Background"] = "1";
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
  if (!response.ok) throw await refusal(response, path);
  const data = await response.json().catch(() => null);
  if (data === null) throw new ApiError(response.status, UNREACHABLE);
  return data as T;
}

export function newSubmissionKey(): string {
  // crypto.randomUUID needs HTTPS; getRandomValues also works on an intranet over HTTP.
  return Array.from(crypto.getRandomValues(new Uint8Array(16)), (byte) =>
    byte.toString(16).padStart(2, "0"),
  ).join("");
}
