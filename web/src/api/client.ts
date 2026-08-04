/* Typed API client with session/CSRF handling (S13 §9, §36; E2 projects/audits/review). */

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

export interface BootstrapResult {
  status: string;
  setup_required: boolean;
  expires_in: number;
}

export interface SetupStatus {
  initialized: boolean;
  product_version: string;
  mode: string;
  health: string;
}

export interface DashboardData {
  service_status: string;
  product_version: string;
  workspace_status: string;
  workspace_path: string;
  data_directory: string;
  log_directory: string;
  launcher_log_path: string;
  backend_log_path: string;
  project_count: number;
  recent_audits: AuditSummary[];
  pending_reviews: number;
  version: string;
  projects: number;
}

export interface AuditSummary {
  audit_id: string;
  project_id: string;
  standard_release: string;
  status: string;
  overall_status: string;
  started_at: string;
  completed_at: string | null;
  pending_review?: number;
}

export interface Project {
  project_id: string;
  name: string;
  path: string;
  detected_stack: string;
  git_branch: string;
  git_dirty: boolean;
  test_command: string;
  imported_at: string;
  last_audit: AuditSummary | null;
  pending_review: number;
}

export interface Evidence {
  evidence_id: string;
  evidence_type: string;
  file: string;
  location: Record<string, unknown> | null;
  excerpt: string;
  normalized_value: string;
  collector: string;
  collector_version: string;
  content_hash: string;
  redaction: string;
}

export interface Finding {
  finding_id: string;
  audit_id: string;
  rule_id: string;
  rule_version: string;
  status: string;
  severity: string;
  confidence: number;
  title: string;
  message: string;
  file: string;
  start_line: number | null;
  end_line: number | null;
  evidence: Evidence[];
  risk: string;
  remediation: string;
  exception: string;
  detected_at: string;
}

export interface Audit {
  audit_id: string;
  project_id: string;
  standard_release: string;
  standard_snapshot: string;
  profile_ids: string[];
  applicability: Array<{ rule_id: string; status: string; reason: string }>;
  findings: Finding[];
  score: {
    overall_status: string;
    overall_score: number;
    coverage: number;
    must_total: number;
    must_passed: number;
    must_failed: number;
    should_total: number;
    should_passed: number;
    should_failed: number;
    review_required: number;
    not_checked: number;
    not_applicable: number;
    validator_errors: number;
  } | null;
  validator_runs: Array<{ validator_id: string; status: string; duration_ms: number }>;
  started_at: string;
  completed_at: string;
  pending_review?: number;
}

export interface ReviewFinding {
  finding_id: string;
  rule_id: string;
  title: string;
  severity: string;
  status: string;
  category: string;
  description: string;
  file_path: string;
  line_or_location: string | null;
  evidence: Evidence[];
  recommendation: string;
  risk: string;
  requires_action: boolean;
  decision: string | null;
  note: string;
}

export interface Review {
  audit_id: string;
  project_id: string;
  status: string;
  findings: ReviewFinding[];
  pending_review: number;
  reviewed_count: number;
  total_requires_action: number;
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
    public code = "",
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
  const response = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers,
    credentials: "same-origin",
  });
  if (!response.ok) {
    let message = `request failed with status ${response.status}`;
    let code = "";
    try {
      const body = (await response.json()) as {
        error?: string;
        code?: string;
        trace_id?: string;
      };
      message = body.error ?? message;
      code = body.code ?? "";
      throw new ApiError(response.status, message, body.trace_id ?? "", code);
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
  setupStatus: () => request<SetupStatus>("/setup/status"),
  diagnostics: () => request<Record<string, unknown>>("/system/diagnostics"),

  bootstrap: () =>
    request<BootstrapResult>("/session/bootstrap", { method: "POST", body: "{}" }),
  setupRun: () =>
    request<Record<string, unknown>>("/setup/run", { method: "POST", body: "{}" }),

  // ---- E2: dashboard / projects / audits / review ------------------------
  dashboard: () => request<DashboardData>("/dashboard"),

  listProjects: () => request<{ projects: Project[] }>("/projects"),
  importProject: (path: string) =>
    request<{ project: Project }>("/projects/import", {
      method: "POST",
      body: JSON.stringify({ path }),
    }),
  getProject: (projectId: string) =>
    request<{ project: Project }>(`/projects/${encodeURIComponent(projectId)}`),
  refreshProject: (projectId: string) =>
    request<{ project: Project }>(`/projects/${encodeURIComponent(projectId)}/refresh`, {
      method: "POST",
      body: "{}",
    }),
  openProject: (projectId: string) =>
    request<{ opened: boolean }>(`/projects/${encodeURIComponent(projectId)}/open`, {
      method: "POST",
      body: "{}",
    }),
  removeProject: (projectId: string) =>
    request<{ removed: boolean }>(`/projects/${encodeURIComponent(projectId)}`, {
      method: "DELETE",
    }),
  openLogs: () =>
    request<{ opened: boolean }>("/settings/open-logs", { method: "POST", body: "{}" }),
  openWorkspace: () =>
    request<{ opened: boolean }>("/settings/open-workspace", {
      method: "POST",
      body: "{}",
    }),

  listAudits: (projectId = "") =>
    request<{ audits: AuditSummary[] }>(
      `/audits${projectId ? `?project_id=${encodeURIComponent(projectId)}` : ""}`,
    ),
  createAudit: (projectId: string) =>
    request<{ audit: Audit }>("/audits", {
      method: "POST",
      body: JSON.stringify({ project_id: projectId }),
    }),
  getAudit: (auditId: string) =>
    request<{ audit: Audit }>(`/audits/${encodeURIComponent(auditId)}`),

  getReview: (auditId: string) =>
    request<{ review: Review }>(`/audits/${encodeURIComponent(auditId)}/review`),
  applyReview: (auditId: string, findingId: string, decision: string, note = "") =>
    request<{ decision: Record<string, unknown>; review: Review }>(
      `/audits/${encodeURIComponent(auditId)}/review`,
      {
        method: "POST",
        body: JSON.stringify({ finding_id: findingId, decision, note }),
      },
    ),
};
