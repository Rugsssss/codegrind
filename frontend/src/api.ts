export class ApiError extends Error {
  status: number;
  data: Record<string, unknown>;

  constructor(status: number, data: Record<string, unknown>) {
    super(firstMessage(data) ?? "Something went wrong. Please try again.");
    this.status = status;
    this.data = data;
  }

  fieldError(field: string) {
    const value = this.data[field];
    return Array.isArray(value) ? String(value[0]) : undefined;
  }

  get isLoggedOut() {
    return (
      this.status === 401 ||
      this.data.detail === "Authentication credentials were not provided."
    );
  }
}

function firstMessage(data: Record<string, unknown>) {
  if (typeof data.detail === "string") return data.detail;

  const nonField = data.non_field_errors;
  if (Array.isArray(nonField)) return String(nonField[0]);

  return undefined;
}

function getCookie(name: string) {
  const match = document.cookie
    .split("; ")
    .find((row) => row.startsWith(name + "="));

  return match ? decodeURIComponent(match.split("=")[1]) : "";
}

export async function api<T = unknown>(
  path: string,
  options: { method?: string; body?: unknown } = {},
): Promise<T> {
  const method = options.method ?? "GET";
  const headers: Record<string, string> = {};

  if (options.body !== undefined) {
    headers["Content-Type"] = "application/json";
  }

  if (method !== "GET") {
    // Login/register are CSRF-protected too, so a fresh visitor needs the
    // cookie before their first POST.
    if (!getCookie("csrftoken")) {
      await fetch("/api/auth/csrf/", { credentials: "include" }).catch(() => {});
    }
    headers["X-CSRFToken"] = getCookie("csrftoken");
  }

  let response: Response;

  try {
    response = await fetch("/api" + path, {
      method,
      headers,
      credentials: "include",
      body:
        options.body !== undefined ? JSON.stringify(options.body) : undefined,
    });
  } catch {
    throw new ApiError(0, {
      detail: "Can't reach the server. Check your connection and try again.",
    });
  }

  if (response.status === 204) {
    if (method !== "GET") announceChange();
    return undefined as T;
  }

  const data = await response.json().catch(() => ({}));

  if (!response.ok) {
    const error = new ApiError(response.status, data);

    // Session ended (30 min inactivity or logged out elsewhere): back to login.
    if (error.isLoggedOut && !["/login", "/signup"].includes(window.location.pathname)) {
      window.location.assign("/login?expired=1");
    }

    throw error;
  }

  if (method !== "GET") announceChange();
  return data as T;
}

/** Fired after every successful change (POST/PATCH/DELETE). The bell listens
 *  so anything the change caused (e.g. a badge unlock) shows up right away
 *  instead of on the next 30-second poll. */
export const DATA_CHANGED_EVENT = "grind:data-changed";

function announceChange() {
  window.dispatchEvent(new Event(DATA_CHANGED_EVENT));
}
