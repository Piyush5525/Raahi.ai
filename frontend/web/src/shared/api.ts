export type Session = { token: string; role: string; username: string };

export class ApiError extends Error {
  constructor(public status: number, public detail: any) {
    super(typeof detail === "string" ? detail : detail?.message ?? "request failed");
  }
}

/** status 0 means the server could not be reached. */
export async function api<T = any>(path: string, token?: string, body?: unknown): Promise<T> {
  let reply: Response;
  try {
    reply = await fetch(path, {
      method: body === undefined ? "GET" : "POST",
      headers: {
        ...(body === undefined ? {} : { "Content-Type": "application/json" }),
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
      },
      body: body === undefined ? undefined : JSON.stringify(body),
      signal: AbortSignal.timeout(15000),
    });
  } catch {
    throw new ApiError(0, "cannot reach the server");
  }
  const data = await reply.json().catch(() => null);
  if (!reply.ok) {
    const detail = data?.detail;
    throw new ApiError(reply.status, Array.isArray(detail) ? "the server refused this input" : detail);
  }
  return data as T;
}

export const saved = (key: string): Session | null => JSON.parse(sessionStorage.getItem(key) ?? "null");
export const keep = (key: string, s: Session | null) =>
  s ? sessionStorage.setItem(key, JSON.stringify(s)) : sessionStorage.removeItem(key);
