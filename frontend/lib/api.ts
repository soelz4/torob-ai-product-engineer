import type { AccountSession } from "./career-types";

let csrfToken = "";

export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
    public fields: Record<string, string> = {},
  ) {
    super(message);
  }
}

function errorMessage(data: unknown, fallback: string): string {
  if (typeof data === "string") return data;
  if (Array.isArray(data))
    return (
      data
        .map((item) => errorMessage(item, ""))
        .filter(Boolean)
        .join(" ") || fallback
    );
  if (data && typeof data === "object")
    return (
      Object.values(data)
        .map((item) => errorMessage(item, ""))
        .filter(Boolean)
        .join(" ") || fallback
    );
  return fallback;
}

async function readResponse<T>(response: Response): Promise<T> {
  const data =
    response.status === 204
      ? undefined
      : await response.json().catch(() => undefined);
  if (!response.ok) {
    const fields =
      data && typeof data === "object" && !Array.isArray(data)
        ? Object.fromEntries(
            Object.entries(data).map(([field, value]) => [
              field,
              errorMessage(value, ""),
            ]),
          )
        : {};
    throw new ApiError(
      response.status,
      errorMessage(data, `Request failed (${response.status})`),
      fields,
    );
  }
  if (
    data &&
    typeof data === "object" &&
    "csrf_token" in data &&
    typeof data.csrf_token === "string"
  )
    csrfToken = data.csrf_token;
  return data as T;
}

export async function getSession(
  signal?: AbortSignal,
): Promise<AccountSession> {
  return readResponse<AccountSession>(
    await fetch("/api/account/session/", {
      cache: "no-store",
      credentials: "same-origin",
      signal,
    }),
  );
}

export async function api<T>(
  url: string,
  method = "GET",
  body?: unknown,
  signal?: AbortSignal,
): Promise<T> {
  const unsafe = !["GET", "HEAD", "OPTIONS"].includes(method);
  if (unsafe && !csrfToken) await getSession(signal);
  const headers: Record<string, string> = {};
  if (unsafe) headers["X-CSRFToken"] = csrfToken;
  if (body !== undefined && !(body instanceof FormData))
    headers["Content-Type"] = "application/json";
  const response = await fetch(url, {
    method,
    headers,
    body:
      body === undefined
        ? undefined
        : body instanceof FormData
          ? body
          : JSON.stringify(body),
    credentials: "same-origin",
    cache: "no-store",
    signal,
  });
  return readResponse<T>(response);
}
