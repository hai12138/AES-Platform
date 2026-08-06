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

export interface OnboardingStep {
  key: string;
  label: string;
  description: string;
  done: boolean;
  action: string;
  href: string;
  detail?: string;
}

export interface OnboardingStatus {
  needed: boolean;
  dismissed: boolean;
  steps: OnboardingStep[];
  project_count: number;
  completed_run: boolean;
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
  task_id?: string | null;
  fix_task_status?: string;
  attempts?: Array<{ task_id: string; attempt_no: number; status: string; created_at: string }>;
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

// ---- E3: generic agent hosts / model providers / code tasks --------------

export interface HostStatus {
  host_id: string;
  host_type: string;
  installed: boolean;
  executable_path: string;
  version: string;
  available: boolean;
  authentication_status: string;
  project_config_status: string;
  last_check: string | null;
  configured: boolean;
  capabilities?: Record<string, boolean>;
}

export interface ProviderStatus {
  provider: string;
  provider_type: string;
  profile_id: string;
  base_url: string;
  model: string;
  secret_ref: string;
  request_timeout: number;
  status: string;
  configured: boolean;
}

export interface ProviderProfile {
  profile_id: string;
  adapter_type: string;
  display_name: string;
  default_base_url: string;
  supported_models: string[];
}

export interface ExecutionProfile {
  profile_id: string;
  name: string;
  host_type: string;
  provider_type: string;
  provider_profile: string;
  provider_connection_id?: string;
  model: string;
  provider_control_mode: string;
  max_model_requests: number;
  allow_paid_overage: boolean;
  enabled?: boolean;
  version?: number;
  updated_at?: string | null;
  referenced_by_tasks?: string[];
}

export interface BudgetRules {
  min_model_requests: number;
  max_model_requests: number;
  default_model_requests: number;
}

// ---- Model-service connections (multi-instance, S13 §2) -------------------

export interface ModelConnection {
  connection_id: string;
  name: string;
  provider_type: string;
  profile_id: string;
  base_url: string;
  model: string;
  secret_ref: string;
  request_timeout: number;
  status: "CONFIGURED" | "MISSING_KEY" | "UNCONFIGURED";
  enabled: boolean;
  is_default: boolean;
  purpose: "planning" | "review" | "coding" | "any";
  allow_untested?: boolean;
  last_test_result: ProviderTestResult | Record<string, never>;
  updated_at?: string;
}

export interface PlanningModelStatus {
  available: boolean;
  connection: ModelConnection | null;
  reason: string;
  failed_connections: Array<{ connection_id: string; name: string; status: string }>;
  recommended_actions: string[];
}

export interface EffectiveSource {
  profile_id: string;
  name: string;
  host_type: string;
  provider_control_mode: string;
  mode_label: string;
  model_source: string;
  connection_name: string;
  connection_id: string;
  provider_type: string;
  provider_profile: string;
  model: string;
  base_url: string;
  secret_masked: string;
  max_model_requests: number;
  allow_paid_overage: boolean;
  applies_fields: string[];
}

export interface FixTaskDraft {
  audit_id: string;
  project_id: string;
  finding_ids: string[];
  findings: Array<{
    finding_id: string;
    rule_id: string;
    title: string;
    severity: string;
    file_path: string | null;
    recommendation: string;
    task_id?: string | null;
  }>;
  goal: string;
  files_allowed: string[];
  acceptance_criteria: string[];
  test_command: string;
  priority: string;
  execution_profile_id: string;
  execution_profile_name: string;
  max_rounds: number;
  budget: { max_model_requests: number; allow_paid_overage: boolean };
  already_linked: Array<{ finding_id: string; task_id?: string | null }>;
}

export interface ProviderTestResult {
  success: boolean;
  provider?: string;
  requested_model: string;
  reported_model: string;
  base_url_host: string;
  latency_ms: number;
  request_id: string;
  error_category: string;
  error: string;
  identity_verified?: boolean;
}

export interface TaskPlan {
  plan_id: string;
  task_id: string;
  goal: string;
  assumptions: string[];
  steps: string[];
  files_allowed: string[];
  files_forbidden: string[];
  test_command: string;
  risk_level: string;
  estimated_model_requests: number;
  rollback_strategy: string;
  status: string;
}

export interface CodeTask {
  task_id: string;
  project_id: string;
  title: string;
  goal: string;
  status: string;
  files_allowed: string[];
  files_forbidden: string[];
  test_command: string;
  acceptance_criteria: string[];
  max_rounds: number;
  plan: TaskPlan | null;
  created_at?: string;
  runs: Array<{ run_id: string; status: string; started_at: string }>;
}

export interface TaskEvent {
  sequence: number;
  event_type: string;
  category: string;
  phase: string;
  status: string;
  message: string;
  source: string;
  timestamp: string;
  metadata?: Record<string, unknown>;
}

export interface TaskTestResult {
  command: string;
  resolved_command?: string;
  python_path?: string;
  env_source?: string;
  exit_code: number | null;
  passed: number;
  failed: number;
  skipped: number;
  stdout: string;
  stderr: string;
  working_directory?: string;
  tree_ref?: string;
  timed_out?: boolean;
  kind?: string;
}

export interface TaskReviewCheck {
  name?: string;
  criterion?: string;
  passed: boolean;
  detail?: string;
  evidence?: string;
}

export interface TaskReview {
  status: string;
  reviewer?: string;
  checks: TaskReviewCheck[];
  detail: string;
}

export interface RunPayload {
  round?: number;
  goal?: string;
  repair?: boolean;
  repair_evidence?: Array<{ criterion?: string; passed?: boolean; evidence?: string }>;
  error?: string;
}

export interface TaskRun {
  run_id: string;
  task_id: string;
  plan_id: string;
  status: string;
  project_path: string;
  baseline_commit: string;
  host_type: string;
  provider_type: string;
  provider_profile: string;
  provider_control_mode?: string;
  requested_model: string;
  reported_model: string;
  model_request_count: number;
  profile_snapshot?: {
    profile_id?: string;
    version?: number;
    max_model_requests?: number;
    host_type?: string;
    _frozen_at?: string;
  };
  cancelled_reason?: string;
  cancelled_by?: string;
  voided?: boolean;
  void_reason?: string;
  preflight?: Array<{ name: string; passed: boolean; detail: string }>;
  policy_violation: Record<string, unknown>;
  diff_summary: { changed_files?: string[]; baseline_commit?: string };
  payload?: RunPayload;
  started_at: string | null;
  completed_at: string | null;
  events: TaskEvent[];
  test_results: TaskTestResult[];
  review: TaskReview | null;
  decisions: Array<{ decision: string; note: string; decided_at: string }>;
  diff: string;
}

// ---- S13 Usability Repair: config center / review guidance / creation ------

export interface ConfigItem {
  key: string;
  group: string;
  zh_name: string;
  english_field: string;
  description: string;
  purpose: string;
  required: boolean;
  default: string;
  example: string;
  risk: string;
  applies_when: string;
  type: string;
  value: unknown;
  value_label?: string;
  options: Array<{ value: string; label: string }>;
  page_href: string;
  configured?: boolean;
  capabilities?: Record<string, boolean>;
}

export interface ConfigGroup {
  key: string;
  zh_name: string;
  description: string;
  items: ConfigItem[];
}

export interface ConfigPreset {
  preset_id: string;
  zh_name: string;
  description: string;
  applies_to: string[];
}

export interface ConfigCatalog {
  groups: ConfigGroup[];
  product_version: string;
  presets: ConfigPreset[];
  secret_policy: string;
}

export interface ReviewActionGuidance {
  what_happens: string[];
  next_steps: string[];
  undo: string;
}

export interface ReviewGuidance {
  approve: ReviewActionGuidance;
  reject: ReviewActionGuidance;
  never_automatic: string;
}

export interface ArchitectureProposal {
  architecture: {
    goal: string;
    tech_stack: string[];
    modules: Array<{ name: string; purpose: string }>;
    directory_structure: string[];
    data_models: Array<{
      name: string;
      fields: Array<{ name: string; type: string; description: string }>;
    }>;
    api_design: Array<{ method: string; path: string; purpose: string }>;
    security_plan: string[];
    testing_plan: string[];
    deployment_plan: string[];
    implementation_steps: string[];
    risks: Array<{ risk: string; mitigation: string }>;
    open_questions: string[];
    milestones: string[];
    acceptance_criteria: string[];
  };
  source: "model" | "template";
  reason: string;
  provider_type?: string;
  profile_id?: string;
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
    public hint = "",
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
    let hint = "";
    try {
      const body = (await response.json()) as {
        error?: string;
        code?: string;
        trace_id?: string;
        hint?: string;
      };
      message = body.error ?? message;
      code = body.code ?? "";
      hint = body.hint ?? "";
      throw new ApiError(response.status, message, body.trace_id ?? "", code, hint);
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

  // ---- First-run experience onboarding -----------------------------------
  onboardingStatus: () => request<{ onboarding: OnboardingStatus }>("/experience/onboarding"),
  dismissOnboarding: () =>
    request<{ status: string; dismissed: boolean }>("/experience/onboarding/dismiss", {
      method: "POST",
      body: "{}",
    }),
  createDemoProject: () =>
    request<{ project: Project }>("/experience/demo-project", { method: "POST", body: "{}" }),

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

  // ---- E3: generic hosts / providers / profiles / tasks ------------------
  e3Hosts: () => request<{ hosts: Array<{ host_type: string; capabilities: Record<string, boolean> }> }>("/e3/hosts"),
  e3HostStatus: (hostType: string) => request<{ host: HostStatus & { host_type: string; configured: boolean } }>(`/e3/hosts/${encodeURIComponent(hostType)}`),
  e3HostDetect: (hostType: string) =>
    request<{ host: { host_type: string; detected: boolean; version: string; capabilities: Record<string, boolean> } }>(
      `/e3/hosts/${encodeURIComponent(hostType)}/detect`,
      { method: "POST", body: "{}" },
    ),
  e3HostTest: (hostType: string) =>
    request<{ host_type: string; success: boolean; version: string }>(
      `/e3/hosts/${encodeURIComponent(hostType)}/test`,
      { method: "POST", body: "{}" },
    ),
  e3Providers: () => request<{ providers: Array<{ provider_type: string; capabilities: Record<string, boolean> }> }>("/e3/providers"),
  e3Profiles: () => request<{ profiles: Array<{ profile_id: string; adapter_type: string; display_name: string; default_base_url: string }> }>("/e3/profiles"),
  e3ProviderStatus: (providerType: string) =>
    request<{ provider: ProviderStatus & { provider_type: string; configured: boolean } }>(`/e3/providers/${encodeURIComponent(providerType)}`),
  e3ProviderConfig: (payload: {
    provider_type?: string;
    profile_id?: string;
    base_url: string;
    model: string;
    api_key?: string;
    use_env_key?: boolean;
    request_timeout?: number;
  }) => request<{ provider: ProviderStatus }>("/e3/providers/config", {
    method: "POST",
    body: JSON.stringify(payload),
  }),
  e3ProviderTest: (providerType = "openai-compatible") =>
    request<ProviderTestResult>(`/e3/providers/${encodeURIComponent(providerType)}/test`, { method: "POST", body: "{}" }),
  e3ProviderRemove: (providerType: string) =>
    request<{ provider_type: string; removed: boolean }>(`/e3/providers/${encodeURIComponent(providerType)}/remove`, { method: "POST", body: "{}" }),
  e3ExecutionProfiles: () => request<{ profiles: ExecutionProfile[] }>("/e3/execution-profiles"),
  e3CreateExecutionProfile: (payload: {
    name: string;
    host_type: string;
    provider_type?: string;
    provider_profile?: string;
    provider_connection_id?: string;
    model?: string;
    max_model_requests?: number;
    allow_paid_overage?: boolean;
  }) => request<{ profile: ExecutionProfile }>("/e3/execution-profiles", { method: "POST", body: JSON.stringify(payload) }),
  e3EffectiveSource: (profileId: string) =>
    request<EffectiveSource>(`/e3/execution-profiles/${encodeURIComponent(profileId)}/effective-source`),
  e3BudgetRules: () => request<BudgetRules>("/e3/budget-rules"),
  e3UpdateExecutionProfile: (profileId: string, payload: Record<string, unknown>) =>
    request<{ profile: ExecutionProfile }>(`/e3/execution-profiles/${encodeURIComponent(profileId)}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  e3CopyExecutionProfile: (profileId: string) =>
    request<{ profile: ExecutionProfile }>(`/e3/execution-profiles/${encodeURIComponent(profileId)}/copy`, { method: "POST", body: "{}" }),
  e3SetProfileEnabled: (profileId: string, enabled: boolean) =>
    request<{ profile: ExecutionProfile }>(`/e3/execution-profiles/${encodeURIComponent(profileId)}/enabled`, {
      method: "POST",
      body: JSON.stringify({ enabled }),
    }),
  e3DeleteExecutionProfile: (profileId: string) =>
    request<{ profile_id: string; removed: boolean }>(`/e3/execution-profiles/${encodeURIComponent(profileId)}`, { method: "DELETE" }),
  e3ProfileReferences: (profileId: string) =>
    request<{ profile: ExecutionProfile; referenced_by_tasks: Array<{ task_id: string }>; effective: EffectiveSource }>(
      `/e3/execution-profiles/${encodeURIComponent(profileId)}/references`,
    ),
  saveSetting: (key: string, value: string) =>
    request<{ key: string; value: string }>("/settings/values", { method: "POST", body: JSON.stringify({ key, value }) }),

  // ---- model-service connections (S13 §2) ---------------------------------
  e3ModelServices: () => request<{ connections: ModelConnection[] }>("/e3/model-services"),
  e3CreateModelService: (payload: Record<string, unknown>) =>
    request<{ connection: ModelConnection }>("/e3/model-services", { method: "POST", body: JSON.stringify(payload) }),
  e3GetModelService: (connectionId: string) =>
    request<{ connection: ModelConnection }>(`/e3/model-services/${encodeURIComponent(connectionId)}`),
  e3UpdateModelService: (connectionId: string, payload: Record<string, unknown>) =>
    request<{ connection: ModelConnection }>(`/e3/model-services/${encodeURIComponent(connectionId)}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  e3CopyModelService: (connectionId: string) =>
    request<{ connection: ModelConnection }>(`/e3/model-services/${encodeURIComponent(connectionId)}/copy`, { method: "POST", body: "{}" }),
  e3TestModelService: (connectionId: string) =>
    request<{ result: ProviderTestResult }>(`/e3/model-services/${encodeURIComponent(connectionId)}/test`, { method: "POST", body: "{}" }),
  e3SetDefaultModelService: (connectionId: string) =>
    request<{ connection: ModelConnection }>(`/e3/model-services/${encodeURIComponent(connectionId)}/set-default`, { method: "POST", body: "{}" }),
  e3SetModelServiceEnabled: (connectionId: string, enabled: boolean) =>
    request<{ connection: ModelConnection }>(`/e3/model-services/${encodeURIComponent(connectionId)}/enabled`, {
      method: "POST",
      body: JSON.stringify({ enabled }),
    }),
  e3ModelServiceReferences: (connectionId: string) =>
    request<{ connection: ModelConnection; execution_profiles: ExecutionProfile[] }>(
      `/e3/model-services/${encodeURIComponent(connectionId)}/references`,
    ),
  e3DeleteModelService: (connectionId: string) =>
    request<{ connection_id: string; removed: boolean }>(`/e3/model-services/${encodeURIComponent(connectionId)}`, { method: "DELETE" }),

  // ---- planning-model diagnosis (S13 §4) ----------------------------------
  e3PlanningModelStatus: () => request<PlanningModelStatus>("/e3/planning-model/status"),

  e3ListTasks: (projectId = "") =>
    request<{ tasks: CodeTask[] }>(`/e3/tasks${projectId ? `?project_id=${encodeURIComponent(projectId)}` : ""}`),
  e3CreateTask: (payload: {
    project_id: string;
    title: string;
    goal: string;
    files_allowed?: string[];
    files_forbidden?: string[];
    test_command?: string;
  }) => request<{ task: CodeTask }>("/e3/tasks", { method: "POST", body: JSON.stringify(payload) }),
  e3GetTask: (taskId: string) =>
    request<{ task: CodeTask }>(`/e3/tasks/${encodeURIComponent(taskId)}`),
  e3GeneratePlan: (taskId: string, executionProfileId = "") =>
    request<{ plan: TaskPlan }>(`/e3/tasks/${encodeURIComponent(taskId)}/plan`, {
      method: "POST",
      body: JSON.stringify({ execution_profile_id: executionProfileId }),
    }),
  e3ApprovePlan: (taskId: string, planId: string) =>
    request<{ plan: TaskPlan }>(
      `/e3/tasks/${encodeURIComponent(taskId)}/plan/${encodeURIComponent(planId)}/approve`,
      { method: "POST", body: "{}" },
    ),
  e3StartRun: (taskId: string, executionProfileId = "", hostKind = "command") =>
    request<{ run: TaskRun }>(`/e3/tasks/${encodeURIComponent(taskId)}/run`, {
      method: "POST",
      body: JSON.stringify({ execution_profile_id: executionProfileId, host_kind: hostKind }),
    }),
  e3GetRun: (runId: string) =>
    request<{ run: TaskRun }>(`/e3/runs/${encodeURIComponent(runId)}`),
  e3CancelRun: (runId: string, reason = "") =>
    request<{ run: TaskRun }>(`/e3/runs/${encodeURIComponent(runId)}/cancel`, {
      method: "POST",
      body: JSON.stringify({ reason, actor: "web" }),
    }),
  e3VoidTask: (taskId: string, reason = "") =>
    request<{ task: CodeTask }>(`/e3/tasks/${encodeURIComponent(taskId)}/void`, {
      method: "POST",
      body: JSON.stringify({ reason, actor: "web" }),
    }),
  e3ArchiveTask: (taskId: string) =>
    request<{ task: CodeTask }>(`/e3/tasks/${encodeURIComponent(taskId)}/archive`, { method: "POST", body: "{}" }),
  e3CloneTask: (taskId: string) =>
    request<{ task: CodeTask }>(`/e3/tasks/${encodeURIComponent(taskId)}/clone`, { method: "POST", body: "{}" }),
  e3Decide: (runId: string, decision: string, note: string) =>
    request<{ run: TaskRun }>(`/e3/runs/${encodeURIComponent(runId)}/decide`, {
      method: "POST",
      body: JSON.stringify({ decision, note }),
    }),
  e3Restore: (runId: string) =>
    request<{ restored: boolean }>(`/e3/runs/${encodeURIComponent(runId)}/restore`, { method: "POST", body: "{}" }),
  e3Report: (runId: string, format = "json") =>
    request<{ report: Record<string, unknown> }>(`/e3/runs/${encodeURIComponent(runId)}/report?format=${format}`),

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
  applyReviewBatch: (
    auditId: string,
    decision: string,
    opts: { finding_ids?: string[]; filter?: Record<string, string>; note?: string },
  ) =>
    request<{ applied: Array<Record<string, unknown>>; review: Review }>(
      `/audits/${encodeURIComponent(auditId)}/review/batch`,
      { method: "POST", body: JSON.stringify({ decision, ...opts }) },
    ),
  reviewGuidance: (auditId: string) =>
    request<{ guidance: ReviewGuidance }>(`/audits/${encodeURIComponent(auditId)}/review-guidance`),
  fixTaskDraft: (auditId: string, findingIds: string[], executionProfileId = "") =>
    request<FixTaskDraft>(
      `/audits/${encodeURIComponent(auditId)}/fix-task-draft`,
      { method: "POST", body: JSON.stringify({ finding_ids: findingIds, execution_profile_id: executionProfileId }) },
    ),
  createFixTask: (
    auditId: string,
    findingIds: string[],
    opts: { execution_profile_id?: string; priority?: string; max_rounds?: number; test_command?: string } = {},
  ) =>
    request<{ task: CodeTask; actionable: string[]; linked?: Record<string, unknown>; conflicted?: Record<string, unknown> }>(
      `/audits/${encodeURIComponent(auditId)}/fix-task`,
      { method: "POST", body: JSON.stringify({ finding_ids: findingIds, ...opts }) },
    ),

  // ---- S13 Usability Repair: config center + demo experience + creation -----
  settings: () => request<{ settings: Array<{ key: string; value: string }> }>("/settings"),
  settingsCatalog: () => request<ConfigCatalog>("/settings/catalog"),

  demoExperience: () =>
    request<{ project: Project; audit: Audit; hint: string }>("/experience/demo-experience", {
      method: "POST",
      body: "{}",
    }),

  projectGenerate: (prompt: string, executionProfileId = "") =>
    request<ArchitectureProposal>("/projects/generate", {
      method: "POST",
      body: JSON.stringify({ prompt, execution_profile_id: executionProfileId }),
    }),
  projectCreate: (
    prompt: string,
    architecture: Record<string, unknown>,
    targetPath: string,
    opts: { execution_profile_id?: string; test_command?: string; python_runtime?: string } = {},
  ) =>
    request<{ project: Project & { generated_files?: string[] }; task: CodeTask }>(
      "/projects/create",
      {
        method: "POST",
        body: JSON.stringify({ prompt, architecture, target_path: targetPath, ...opts }),
      },
    ),
  projectWorkspace: () => request<{ workspace: string }>("/projects/workspace"),
};
