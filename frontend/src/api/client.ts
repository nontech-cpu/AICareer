const API_BASE = import.meta.env.VITE_API_BASE_URL || "/api/v1";

export function getAccessToken(): string | null {
  return localStorage.getItem("acp_access_token");
}

export function setTokens(access: string, refresh?: string): void {
  localStorage.setItem("acp_access_token", access);
  if (refresh) localStorage.setItem("acp_refresh_token", refresh);
}

export function clearTokens(): void {
  localStorage.removeItem("acp_access_token");
  localStorage.removeItem("acp_refresh_token");
}

async function tryRefresh(): Promise<string | null> {
  const refresh = localStorage.getItem("acp_refresh_token");
  if (!refresh) return null;
  const res = await fetch(`${API_BASE}/auth/refresh`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ refresh_token: refresh }),
  });
  if (!res.ok) {
    clearTokens();
    return null;
  }
  const data = await res.json();
  setTokens(data.access_token);
  return data.access_token;
}

export async function apiFetch<T>(path: string, options: RequestInit = {}): Promise<T> {
  const headers = new Headers(options.headers || {});
  const token = getAccessToken();
  if (token) headers.set("Authorization", `Bearer ${token}`);
  if (!(options.body instanceof FormData) && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }

  let res = await fetch(`${API_BASE}${path}`, { ...options, headers });
  const isPublicAuth =
    path.startsWith("/auth/password/") ||
    path.startsWith("/auth/otp/") ||
    path.startsWith("/auth/institution/") ||
    path.startsWith("/auth/company/");
  if (res.status === 401 && token && !isPublicAuth) {
    const nextToken = await tryRefresh();
    if (nextToken) {
      headers.set("Authorization", `Bearer ${nextToken}`);
      res = await fetch(`${API_BASE}${path}`, { ...options, headers });
    }
  }

  if (!res.ok) {
    const errBody = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(errBody.detail || `Request failed (${res.status})`);
  }
  return res.json() as Promise<T>;
}
