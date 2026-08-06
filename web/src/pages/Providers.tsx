import { useState } from "react";
import { api, type ModelConnection, type ProviderTestResult } from "../api/client";
import { useApi, useToast } from "../lib/hooks";
import { Badge, Card, Dialog, ErrorBanner, Loading, ModuleGuide, ToastStack } from "../components/ui";

const TYPE_LABEL: Record<string, string> = {
  "openai-compatible": "OpenAI 兼容",
  deterministic: "确定性（离线）",
};

const PURPOSE_LABEL: Record<string, string> = {
  planning: "AES 规划",
  review: "AES 审查",
  coding: "Coding Agent",
  any: "通用",
};

const STATUS_META: Record<string, { label: string; tone: "ok" | "warn" | "dim" }> = {
  CONFIGURED: { label: "已配置", tone: "ok" },
  MISSING_KEY: { label: "缺少密钥", tone: "warn" },
  UNCONFIGURED: { label: "未配置", tone: "dim" },
};

interface ConnForm {
  name: string;
  provider_type: string;
  profile_id: string;
  base_url: string;
  model: string;
  api_key: string;
  use_env: boolean;
  env_var: string;
  purpose: string;
  request_timeout: number;
  allow_untested: boolean;
}

const EMPTY_FORM: ConnForm = {
  name: "",
  provider_type: "openai-compatible",
  profile_id: "custom-openai",
  base_url: "",
  model: "",
  api_key: "",
  use_env: false,
  env_var: "ANTHROPIC_AUTH_TOKEN",
  purpose: "any",
  request_timeout: 30,
  allow_untested: false,
};

const WIZARD_STEPS = [
  "选择接口类型",
  "供应商预设",
  "填写地址和密钥",
  "获取或填写模型",
  "测试连接",
];

export function Providers() {
  const connections = useApi(() => api.e3ModelServices(), []);
  const profiles = useApi(() => api.e3Profiles(), []);
  const { items, push, remove } = useToast();

  const [devMode, setDevMode] = useState(false);
  // Wizard state (添加模型服务).
  const [wizardOpen, setWizardOpen] = useState(false);
  const [step, setStep] = useState(0);
  const [form, setForm] = useState<ConnForm>(EMPTY_FORM);
  const [wizardTest, setWizardTest] = useState<ProviderTestResult | null>(null);
  const [busy, setBusy] = useState("");
  // Edit / delete flows.
  const [editing, setEditing] = useState<ModelConnection | null>(null);
  const [deleteTarget, setDeleteTarget] = useState<ModelConnection | null>(null);
  const [references, setReferences] = useState<Array<{ profile_id: string; name: string }>>([]);
  const [checkingRefs, setCheckingRefs] = useState(false);

  const openWizard = () => {
    setForm(EMPTY_FORM);
    setStep(0);
    setWizardTest(null);
    setWizardOpen(true);
  };

  const saveConnection = async (payload: Record<string, unknown>, successMsg: string) => {
    try {
      if (editing) {
        await api.e3UpdateModelService(editing.connection_id, payload);
      } else {
        await api.e3CreateModelService(payload);
      }
      push("ok", successMsg);
      setWizardOpen(false);
      setEditing(null);
      setForm({ ...form, api_key: "" });
      connections.reload();
    } catch (err) {
      push("err", err instanceof Error ? err.message : "保存失败");
    }
  };

  const submitWizard = async () => {
    setBusy("save");
    try {
      await saveConnection(
        {
          name: form.name,
          provider_type: form.provider_type,
          profile_id: form.profile_id,
          base_url: form.base_url,
          model: form.model,
          api_key: form.api_key || undefined,
          use_env_key: form.use_env,
          env_var: form.env_var,
          purpose: form.purpose,
          request_timeout: form.request_timeout,
          allow_untested: form.allow_untested,
        },
        "模型服务连接已保存",
      );
    } finally {
      setBusy("");
    }
  };

  const testWizard = async () => {
    setBusy("test");
    setWizardTest(null);
    try {
      // Test the ephemeral form fields (not yet saved) via a temp connection.
      const created = await api.e3CreateModelService({
        name: form.name || "临时测试",
        provider_type: form.provider_type,
        profile_id: form.profile_id,
        base_url: form.base_url,
        model: form.model,
        api_key: form.api_key || undefined,
        use_env_key: form.use_env,
        env_var: form.env_var,
        purpose: form.purpose,
      });
      const result = await api.e3TestModelService(created.connection.connection_id);
      setWizardTest(result.result);
      await api.e3DeleteModelService(created.connection.connection_id);
    } catch (err) {
      setWizardTest({
        success: false,
        requested_model: form.model,
        reported_model: "",
        base_url_host: "",
        latency_ms: 0,
        request_id: "",
        error_category: "",
        error: err instanceof Error ? err.message : "连接测试失败",
      });
    } finally {
      setBusy("");
    }
  };

  const [editRefs, setEditRefs] = useState<Array<{ profile_id: string; name: string }>>([]);

  const edit = (conn: ModelConnection) => {
    setEditing(conn);
    setEditRefs([]);
    api
      .e3ModelServiceReferences(conn.connection_id)
      .then((refs) => setEditRefs(refs.execution_profiles))
      .catch(() => setEditRefs([]));
    setForm({
      name: conn.name,
      provider_type: conn.provider_type,
      profile_id: conn.profile_id,
      base_url: conn.base_url,
      model: conn.model,
      api_key: "",
      use_env: false,
      env_var: conn.secret_ref.startsWith("env:") ? conn.secret_ref.slice(4) : "ANTHROPIC_AUTH_TOKEN",
      purpose: conn.purpose,
      request_timeout: conn.request_timeout,
      allow_untested: Boolean(conn.allow_untested),
    });
  };

  const submitEdit = async () => {
    setBusy("save");
    try {
      await saveConnection(
        {
          name: form.name,
          provider_type: form.provider_type,
          profile_id: form.profile_id,
          base_url: form.base_url,
          model: form.model,
          api_key: form.api_key || undefined,
          clear_secret: editing && editing.secret_ref ? false : undefined,
          purpose: form.purpose,
          request_timeout: form.request_timeout,
          allow_untested: form.allow_untested,
        },
        "模型服务连接已更新",
      );
    } finally {
      setBusy("");
    }
  };

  const requestDelete = async (conn: ModelConnection) => {
    setCheckingRefs(true);
    try {
      const refs = await api.e3ModelServiceReferences(conn.connection_id);
      setReferences(refs.execution_profiles);
      setDeleteTarget(conn);
    } catch (err) {
      push("err", err instanceof Error ? err.message : "删除检查失败");
    } finally {
      setCheckingRefs(false);
    }
  };

  const confirmDelete = async () => {
    if (!deleteTarget) return;
    setBusy("delete");
    try {
      await api.e3DeleteModelService(deleteTarget.connection_id);
      push("ok", "模型服务连接已删除");
      setDeleteTarget(null);
      connections.reload();
    } catch (err) {
      push("err", err instanceof Error ? err.message : "删除失败");
    } finally {
      setBusy("");
    }
  };

  const toggleEnabled = async (conn: ModelConnection) => {
    try {
      await api.e3SetModelServiceEnabled(conn.connection_id, !conn.enabled);
      connections.reload();
    } catch (err) {
      push("err", err instanceof Error ? err.message : "切换失败");
    }
  };

  const setDefault = async (conn: ModelConnection) => {
    try {
      await api.e3SetDefaultModelService(conn.connection_id);
      push("ok", `已设为默认：${conn.name}`);
      connections.reload();
    } catch (err) {
      push("err", err instanceof Error ? err.message : "设置失败");
    }
  };

  const copyConn = async (conn: ModelConnection) => {
    try {
      const clone = await api.e3CopyModelService(conn.connection_id);
      push("ok", `已复制为：${clone.connection.name}`);
      connections.reload();
    } catch (err) {
      push("err", err instanceof Error ? err.message : "复制失败");
    }
  };

  const testConn = async (conn: ModelConnection) => {
    try {
      await api.e3TestModelService(conn.connection_id);
      connections.reload();
    } catch (err) {
      push("err", err instanceof Error ? err.message : "测试失败");
    }
  };

  const matchingProfiles = profiles.data?.profiles.filter(
    (p) => p.adapter_type === form.provider_type,
  ) ?? [];

  const statusMeta = (status: string) =>
    STATUS_META[status] ?? { label: status, tone: "dim" as const };

  return (
    <div>
      <h1 className="page-title">模型服务</h1>
      <p className="page-subtitle">Model Provider · 模型服务连接（可多连接、多模型并存）</p>

      <ModuleGuide
        title="模型从哪里调用？"
        when="需要让 AES 或 Coding Agent 使用某个模型服务时"
        affects="创建执行方案、生成架构方案（AES 规划模型）以及任务运行时的模型调用"
        beginner="点击「添加模型服务」，按向导选择接口类型 → 供应商预设 → 地址密钥 → 模型 → 测试 → 保存。"
      >
        <p>
          <strong>Deterministic</strong>：离线测试与可重复回放使用，不是真实 LLM（默认隐藏在开发者模式）。
          <strong>OpenAI Compatible</strong>：通用模型接口适配器，可连接多个兼容服务（含 Xiaomi MiMo、DeepSeek 等）。
          <strong>Provider Profile</strong> 是具体服务地址、模型、密钥引用和参数的可复用配置。
          Xiaomi MiMo 只是 OpenAI Compatible 下的供应商预设，不是独立的 Provider 类型。
        </p>
      </ModuleGuide>

      {connections.error && <ErrorBanner message={connections.error} />}

      <div className="actions" style={{ marginTop: 0 }}>
        <button className="btn btn-primary" onClick={openWizard}>
          添加模型服务
        </button>
        <label className="btn btn-ghost" style={{ cursor: "pointer" }}>
          <input
            type="checkbox"
            checked={devMode}
            onChange={(e) => setDevMode(e.target.checked)}
            style={{ marginRight: "0.4rem" }}
          />
          开发者模式（显示确定性离线 Provider）
        </label>
      </div>

      {connections.data &&
        connections.data.connections.length > 0 &&
        !connections.data.connections.some((c) => c.is_default) && (
          <p className="hint" style={{ marginBottom: "0.75rem" }}>
            尚未设置默认模型服务连接。可点击任意连接的「设为默认」；默认连接用于未指定用途时的通用场景。
          </p>
        )}

      {connections.loading && !connections.data && <Loading />}
      {!connections.loading && connections.data && connections.data.connections.length === 0 && (
        <div className="empty-state">
          <div className="empty-icon">🔌</div>
          <p>还没有任何模型服务连接</p>
          <p className="muted">点击「添加模型服务」创建第一个连接。</p>
        </div>
      )}

      <div className="grid">
        {connections.data?.connections.map((conn) => {
          const st = statusMeta(conn.status);
          return (
            <Card key={conn.connection_id} className="conn-card">
              <div className="conn-card-head">
                <h3>{conn.name}</h3>
                <Badge label={st.label} tone={st.tone} />
                {conn.is_default && <Badge label="默认" tone="info" />}
                {conn.enabled ? <Badge label="已启用" tone="ok" /> : <Badge label="已禁用" tone="dim" />}
              </div>
              <dl className="kv">
                <dt>接口类型</dt>
                <dd>{TYPE_LABEL[conn.provider_type] ?? conn.provider_type}</dd>
                <dt>用途</dt>
                <dd>{PURPOSE_LABEL[conn.purpose] ?? conn.purpose}</dd>
                <dt>模型</dt>
                <dd>{conn.model || "—"}</dd>
                <dt>服务地址</dt>
                <dd className="mono">{conn.base_url || "—"}</dd>
                <dt>密钥</dt>
                <dd>
                  {conn.secret_ref ? (
                    conn.secret_ref.startsWith("env:")
                      ? `环境变量 ${conn.secret_ref.slice(4)}`
                      : conn.secret_ref.startsWith("session:")
                        ? "本会话密钥（界面不显示明文）"
                        : "已配置（不显示明文）"
                  ) : (
                    "未配置"
                  )}
                </dd>
              </dl>
              {conn.last_test_result && (conn.last_test_result as ProviderTestResult).success !== undefined && (
                <p className="muted" style={{ marginTop: "0.5rem" }}>
                  <Badge
                    label={(conn.last_test_result as ProviderTestResult).success ? "测试通过" : "测试失败"}
                    tone={(conn.last_test_result as ProviderTestResult).success ? "ok" : "err"}
                  />
                  {" "}
                  {(conn.last_test_result as ProviderTestResult).reported_model || ""} ·{" "}
                  {(conn.last_test_result as ProviderTestResult).latency_ms}ms
                  {conn.last_test_result.error ? ` · ${conn.last_test_result.error}` : ""}
                </p>
              )}
              <div className="conn-actions">
                <button className="btn btn-sm btn-secondary" onClick={() => edit(conn)}>编辑</button>
                <button className="btn btn-sm btn-secondary" onClick={() => void copyConn(conn)}>复制</button>
                <button className="btn btn-sm btn-secondary" onClick={() => void testConn(conn)}>测试</button>
                {!conn.is_default && (
                  <button className="btn btn-sm btn-ghost" onClick={() => void setDefault(conn)}>设为默认</button>
                )}
                <button className="btn btn-sm btn-ghost" onClick={() => void toggleEnabled(conn)}>
                  {conn.enabled ? "禁用" : "启用"}
                </button>
                <button className="btn btn-sm btn-danger" onClick={() => void requestDelete(conn)} disabled={checkingRefs}>
                  删除
                </button>
              </div>
            </Card>
          );
        })}
      </div>

      {/* -------- 添加模型服务 wizard -------- */}
      {wizardOpen && (
        <Dialog
          title="添加模型服务"
          onCancel={() => setWizardOpen(false)}
          onConfirm={() => void submitWizard()}
          confirmLabel={busy === "save" ? "保存中…" : "保存"}
          busy={busy === "save"}
        >
          <div className="stepper">
            {WIZARD_STEPS.map((label, index) => (
              <span key={label} className={`step ${index === step ? "active" : ""} ${index < step ? "done" : ""}`}>
                {index + 1}. {label}
              </span>
            ))}
          </div>

          {step === 0 && (
            <div className="field">
              <label htmlFor="conn-type">选择接口类型</label>
              <select
                id="conn-type"
                className="select"
                value={form.provider_type}
                onChange={(e) => {
                  const t = e.target.value;
                  setForm({ ...form, provider_type: t, profile_id: t === "deterministic" ? "deterministic" : "custom-openai" });
                }}
              >
                <option value="openai-compatible">OpenAI 兼容（通用模型接口适配器）</option>
                {devMode && <option value="deterministic">Deterministic（离线，非真实 LLM）</option>}
              </select>
              <p className="hint">OpenAI Compatible 可连接多个兼容服务；Deterministic 仅用于离线测试与可重复回放。</p>
            </div>
          )}

          {step === 1 && (
            <div className="field">
              <label htmlFor="conn-profile">供应商预设（可省略，仅预填参数）</label>
              <select
                id="conn-profile"
                className="select"
                value={form.profile_id}
                onChange={(e) => setForm({ ...form, profile_id: e.target.value })}
              >
                <option value="">自定义（不使用预设）</option>
                {matchingProfiles.map((profile) => (
                  <option key={profile.profile_id} value={profile.profile_id}>
                    {profile.display_name}
                  </option>
                ))}
              </select>
              <p className="hint">Xiaomi MiMo、DeepSeek 等只是兼容预设，不是独立 Provider 类型。</p>
            </div>
          )}

          {step === 2 && (
            <>
              <div className="field">
                <label htmlFor="conn-base">服务地址（Base URL）</label>
                <input
                  id="conn-base"
                  className="input"
                  placeholder={["https:", "//api.example.com/v1"].join("")}
                  value={form.base_url}
                  onChange={(e) => setForm({ ...form, base_url: e.target.value })}
                />
              </div>
              <div className="field">
                <label htmlFor="conn-key">API Key（仅本次会话内存，界面不显示明文）</label>
                <input
                  id="conn-key"
                  type="password"
                  className="input"
                  placeholder="留空则使用环境变量"
                  value={form.api_key}
                  onChange={(e) => setForm({ ...form, api_key: e.target.value })}
                />
              </div>
              <label className="field" style={{ display: "block" }}>
                <input
                  type="checkbox"
                  checked={form.use_env}
                  onChange={(e) => setForm({ ...form, use_env: e.target.checked })}
                  style={{ marginRight: "0.4rem" }}
                />
                使用环境变量
              </label>
              {form.use_env && (
                <div className="field">
                  <label htmlFor="conn-env">环境变量名</label>
                  <input
                    id="conn-env"
                    className="input"
                    value={form.env_var}
                    onChange={(e) => setForm({ ...form, env_var: e.target.value })}
                  />
                </div>
              )}
            </>
          )}

          {step === 3 && (
            <>
              <div className="field">
                <label htmlFor="conn-model">模型名称</label>
                <input
                  id="conn-model"
                  className="input"
                  placeholder="如 gpt-4o / MiMo-7B"
                  value={form.model}
                  onChange={(e) => setForm({ ...form, model: e.target.value })}
                />
              </div>
              <div className="field">
                <label htmlFor="conn-name">连接名称</label>
                <input
                  id="conn-name"
                  className="input"
                  placeholder="如：小米 MiMo 连接"
                  value={form.name}
                  onChange={(e) => setForm({ ...form, name: e.target.value })}
                />
              </div>
              <div className="field">
                <label htmlFor="conn-purpose">默认用途</label>
                <select
                  id="conn-purpose"
                  className="select"
                  value={form.purpose}
                  onChange={(e) => setForm({ ...form, purpose: e.target.value })}
                >
                  <option value="planning">AES 规划模型（生成需求、架构和里程碑）</option>
                  <option value="any">通用（AES 规划 / Coding Agent 均可使用）</option>
                  <option value="coding">Coding Agent 模型（由执行器使用）</option>
                  <option value="review">AES 审查模型</option>
                </select>
              </div>
              <label className="field" style={{ display: "block" }}>
                <input
                  type="checkbox"
                  checked={form.allow_untested}
                  onChange={(e) => setForm({ ...form, allow_untested: e.target.checked })}
                  style={{ marginRight: "0.4rem" }}
                />
                允许未测试即使用（首次引导据此判定完成）
              </label>
            </>
          )}

          {step === 4 && (
            <div>
              <p className="muted">点击「测试连接」验证地址、模型与密钥是否可用，测试结果会随连接持久保存。</p>
              <div className="actions" style={{ margin: "0.5rem 0" }}>
                <button className="btn btn-secondary" onClick={() => void testWizard()} disabled={busy === "test"}>
                  {busy === "test" ? "测试中…" : "测试连接"}
                </button>
              </div>
              {wizardTest && (
                <div className="finding">
                  <p>
                    <Badge label={wizardTest.success ? "连接成功" : "连接失败"} tone={wizardTest.success ? "ok" : "err"} />{" "}
                    {wizardTest.requested_model} → {wizardTest.reported_model}
                  </p>
                  <p className="muted">
                    {wizardTest.base_url_host || ""} · {wizardTest.latency_ms}ms
                    {wizardTest.request_id ? ` · ${wizardTest.request_id}` : ""}
                  </p>
                  {wizardTest.error && <p className="muted">{wizardTest.error}</p>}
                </div>
              )}
            </div>
          )}

          <div className="dialog-actions" style={{ marginTop: "1rem" }}>
            <button
              className="btn btn-secondary"
              onClick={() => (step === 0 ? setWizardOpen(false) : setStep(step - 1))}
            >
              上一步
            </button>
            {step < WIZARD_STEPS.length - 1 ? (
              <button className="btn btn-primary" onClick={() => setStep(step + 1)}>
                下一步
              </button>
            ) : (
              <button className="btn btn-primary" onClick={() => void submitWizard()} disabled={busy === "save"}>
                {busy === "save" ? "保存中…" : "保存连接"}
              </button>
            )}
          </div>
        </Dialog>
      )}

      {/* -------- 编辑 -------- */}
      {editing && (
        <Dialog
          title={`编辑模型服务：${editing.name}`}
          onCancel={() => setEditing(null)}
          onConfirm={() => void submitEdit()}
          confirmLabel={busy === "save" ? "保存中…" : "保存"}
          busy={busy === "save"}
        >
          <div className="field">
            <label>连接名称</label>
            <input className="input" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
          </div>
          <div className="field">
            <label>接口类型</label>
            <input className="input" value={TYPE_LABEL[editing.provider_type] ?? editing.provider_type} disabled />
          </div>
          <div className="field">
            <label>服务地址（Base URL）</label>
            <input className="input" value={form.base_url} onChange={(e) => setForm({ ...form, base_url: e.target.value })} />
          </div>
          <div className="field">
            <label>模型名称</label>
            <input className="input" value={form.model} onChange={(e) => setForm({ ...form, model: e.target.value })} />
          </div>
          <div className="field">
            <label>API Key（重新填写以替换；留空则保留原有密钥引用）</label>
            <input
              type="password"
              className="input"
              placeholder={editing.secret_ref ? "已配置密钥（不显示明文）" : "未配置"}
              value={form.api_key}
              onChange={(e) => setForm({ ...form, api_key: e.target.value })}
            />
          </div>
          {editRefs.length > 0 && (
            <p className="hint">
              ⚠ 该连接被 {editRefs.length} 个执行方案引用
              （{editRefs.map((r) => r.name).join("、")}）。修改将影响这些方案下次运行时的模型来源。
            </p>
          )}
          <div className="field">
            <label>默认用途</label>
            <select className="select" value={form.purpose} onChange={(e) => setForm({ ...form, purpose: e.target.value })}>
              <option value="planning">AES 规划模型</option>
              <option value="any">通用</option>
              <option value="coding">Coding Agent 模型</option>
              <option value="review">AES 审查模型</option>
            </select>
          </div>
        </Dialog>
      )}

      {/* -------- 删除前引用检查 -------- */}
      {deleteTarget && (
        <Dialog
          title="删除模型服务连接"
          danger
          onCancel={() => setDeleteTarget(null)}
          onConfirm={() => void confirmDelete()}
          confirmLabel={busy === "delete" ? "删除中…" : "确认删除"}
          busy={busy === "delete"}
        >
          {references.length > 0 ? (
            <>
              <p className="error-banner">
                该连接被 {references.length} 个执行方案引用，无法删除。请先在这些执行方案中改用其他连接或 Host 自行管理模型。
              </p>
              <ul>
                {references.map((ref) => (
                  <li key={ref.profile_id}>
                    {ref.name}（{ref.profile_id}）
                  </li>
                ))}
              </ul>
            </>
          ) : (
            <>
              <p>确认删除连接「{deleteTarget.name}」？</p>
              <p className="muted">删除后该连接不再可用于任何执行方案。</p>
            </>
          )}
        </Dialog>
      )}

      <ToastStack items={items} onRemove={remove} />
    </div>
  );
}
