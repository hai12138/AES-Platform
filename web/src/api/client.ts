/* Typed API client with session/CSRF handling (S13 §9, §36). */

export interface HealthResponse {
  status: string;
  version: string;
  checks: Array<{ component: string; status: string; detail: string }>;
}

export interface SystemInfo {
  product_version: string;
  schema_version: number;
  web_asset_version: string;
  mode: string;
}

export interface Paginated<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
}

export interface Operation {
  operation_id: string;
  operation_type: string;
  status: string;
  progress: number;
  current_step: string;
  started_at: string;
  completed_at: string;
  cancellable: boolean;
  approval_required: boolean;
  result_ref: string;
  error: string;
  warnings: string[];
  trace_id: string;
}

export interface DashboardData {
  system_status: Record<string, unknown>;
  version: string;
  schema_version: number;
  standard_release: string;
  projects: number;
  operations: number;
  backups: number;
  warnings: string[];
}

export interface BootstrapResult {
  status: string;
  setup_required: boolean;
  expires_in: number;
}

const API_BASE = "/api/v1";

function csrfToken(): string {
  const raw = document.cookie
    .split("; ")
    .find((entry) => entry.startsWith("aes_csrf="));
  return raw ? decodeURIComponent(raw.split("=")[1] ?? "") : "";
}

export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
    public traceId = "",
  ) {
    super(message);
  }
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers: Record<string, string> = {
    Accept: "application/json",
    ...(init.body ? { "Content-Type": "application/json" } : {}),
  };
  if (init.method && init.method !== "GET" && init.method !== "HEAD") {
    headers["x-csrf-token"] = csrfToken();
  }
  const response = await fetch(`${API_BASE}${path}`, { ...init, headers, credentials: "same-origin" });
  if (!response.ok) {
    let message = `request failed with status ${response.status}`;
    try {
      const body = (await response.json()) as { error?: string; trace_id?: string };
      message = body.error ?? message;
      throw new ApiError(response.status, message, body.trace_id ?? "");
    } catch (error) {
      if (error instanceof ApiError) throw error;
      throw new ApiError(response.status, message);
    }
  }
  return (await response.json()) as T;
}

export const api = {
  health: () => request<HealthResponse>("/health"),
  systemInfo: () => request<SystemInfo>("/system/info"),
  dashboard: () => request<DashboardData>("/dashboard"),
  operations: () => request<{ operations: Operation[] }>("/operations"),
  operation: (id: string) => request<{ operation: Operation }>(`/operations/${id}`),
  standards: (page = 1, pageSize = 50) =>
    request<Paginated<Record<string, unknown>>>(`/standards?page=${page}&page_size=${pageSize}`),
  workflows: (page = 1, pageSize = 50) =>
    request<Paginated<Record<string, unknown>>>(`/workflows?page=${page}&page_size=${pageSize}`),
  skills: (page = 1, pageSize = 50) =>
    request<Paginated<Record<string, unknown>>>(`/skills?page=${page}&page_size=${pageSize}`),
  projects: (page = 1, pageSize = 50) =>
    request<Paginated<Record<string, unknown>>>(`/projects?page=${page}&page_size=${pageSize}`),
  backups: () => request<{ backups: Array<Record<string, unknown>> }>("/backups"),
  createOperation: (type: string, idempotencyKey: string) =>
    request<Operation>("/operations", {
      method: "POST",
      body: JSON.stringify({ operation_type: type, idempotency_key: idempotencyKey }),
    }),
  bootstrap: () =>
    request<BootstrapResult>("/session/bootstrap", { method: "POST", body: "{}" }),
  setupStatus: () =>
    request<{ initialized: boolean; product_version: string; mode: string; health: string }>(
      "/setup/status",
    ),
  diagnostics: () => request<Record<string, unknown>>("/system/diagnostics"),
};
