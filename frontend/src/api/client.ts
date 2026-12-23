import type { AuthResponse } from "@/lib/types";

const SERVER_URL_KEY = "agriguardian_server_url";

export function getApiBaseUrl(): string {
  try {
    const saved = window.localStorage.getItem(SERVER_URL_KEY);
    if (saved && saved.trim()) {
      return saved.trim().replace(/\/+$/, "");
    }
  } catch {
    // Ignore storage errors (private mode, restricted webview)
  }
  return "";
}

export function setApiBaseUrl(url: string): void {
  const clean = url.trim().replace(/\/+$/, "");
  if (!clean) {
    window.localStorage.removeItem(SERVER_URL_KEY);
  } else {
    window.localStorage.setItem(SERVER_URL_KEY, clean);
  }
}

export class ApiError extends Error {
  status: number;
  detail: string;
  data: unknown;

  constructor(status: number, detail: string, data?: unknown) {
    super(detail);
    this.name = "ApiError";
    this.status = status;
    this.detail = detail;
    this.data = data;
  }
}

let getTokenFn: () => string | null = () => null;
let onRefreshedFn: (auth: AuthResponse) => void = () => {};
let onAuthLostFn: () => void = () => {};
let refreshInFlight: Promise<AuthResponse | null> | null = null;

export function bindAuthHandlers(handlers: {
  getAccessToken: () => string | null;
  onRefreshed: (auth: AuthResponse) => void;
  onAuthLost: () => void;
}) {
  getTokenFn = handlers.getAccessToken;
  onRefreshedFn = handlers.onRefreshed;
  onAuthLostFn = handlers.onAuthLost;
}

function extractErrorDetail(body: unknown, fallback: string): string {
  if (typeof body === "object" && body !== null) {
    const rec = body as Record<string, unknown>;
    if (typeof rec.detail === "string") return rec.detail;
    if (typeof rec.message === "string") return rec.message;
    if (Array.isArray(rec.detail) && rec.detail.length > 0) {
      const first = rec.detail[0] as Record<string, unknown>;
      if (typeof first?.msg === "string") return first.msg;
    }
  }
  return fallback;
}

async function performRefresh(): Promise<AuthResponse | null> {
  if (!refreshInFlight) {
    refreshInFlight = (async () => {
      try {
        const res = await fetch(`${getApiBaseUrl()}/api/v1/auth/refresh`, {
          method: "POST",
          credentials: "include",
          headers: { "Content-Type": "application/json" },
        });
        if (!res.ok) return null;
        const auth = (await res.json()) as AuthResponse;
        onRefreshedFn(auth);
        return auth;
      } catch {
        return null;
      } finally {
        refreshInFlight = null;
      }
    })();
  }
  return refreshInFlight;
}

export async function apiRequest<T>(
  path: string,
  options: RequestInit & { skipAuth?: boolean; retryOn401?: boolean } = {},
): Promise<T> {
  const { skipAuth = false, retryOn401 = true, headers: extraHeaders, ...rest } = options;
  const headers = new Headers(extraHeaders);
  if (rest.body && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  if (!skipAuth) {
    const token = getTokenFn();
    if (token) {
      headers.set("Authorization", `Bearer ${token}`);
    }
  }

  let response: Response;
  try {
    response = await fetch(`${getApiBaseUrl()}${path}`, {
      ...rest,
      headers,
      credentials: "include",
    });
  } catch {
    throw new ApiError(0, "Network error: unable to reach the AgriGuardian server.");
  }

  if (response.status === 401 && !skipAuth && retryOn401) {
    const refreshed = await performRefresh();
    if (refreshed) {
      return apiRequest<T>(path, { ...options, retryOn401: false });
    }
    onAuthLostFn();
  }

  let body: unknown = null;
  const contentType = response.headers.get("content-type") ?? "";
  if (contentType.includes("application/json")) {
    try {
      body = await response.json();
    } catch {
      body = null;
    }
  }

  if (!response.ok) {
    throw new ApiError(
      response.status,
      extractErrorDetail(body, `Request failed with status ${response.status}.`),
      body,
    );
  }
  return body as T;
}

export { performRefresh };
