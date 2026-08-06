import { useState } from "react";
import { api, type BudgetRules, type EffectiveSource, type ExecutionProfile } from "../api/client";
import { useApi, useToast } from "../lib/hooks";
import { Badge, Card, Dialog, ErrorBanner, Loading, ModuleGuide, ToastStack } from "../components/ui";
import { controlModeMeta, formatDate } from "../lib/status";

export function ExecutionProfiles() {
  const { data, loading, error, reload } = useApi(() => api.e3ExecutionProfiles(), []);
  const hosts = useApi(() => api.e3Hosts(), []);
  const connections = useApi(() => api.e3ModelServices(), []);
  const rulesApi = useApi<BudgetRules>(() => api.e3BudgetRules(), []);
  const { items, push, remove } = useToast();

  const rules = rulesApi.data;
  const maxBudget = rules?.max_model_requests ?? 100;

  const [name, setName] = useState("");
  const [hostType, setHostType] = useState("command");
  const [connectionId, setConnectionId] = useState("");
  const [providerType, setProviderType] = useState("");
  const [model, setModel] = useState("");
  const [budget, setBudget] = useState(20);
  const [busy, setBusy] = useState(false);
  const [preview, setPreview] = useState<Record<string, EffectiveSource>>({});

  // Edit / delete / copy state.
  const [editing, setEditing] = useState<ExecutionProfile | null>(null);
  const [editName, setEditName] = useState("");
  const [editModel, setEditModel] = useState("");
  const [editBudget, setEditBudget] = useState(20);
  const [editEnabled, setEditEnabled] = useState(true);
  const [editRefs, setEditRefs] = useState<Array<{ task_id: string }>>([]);
  const [deleteTarget, setDeleteTarget] = useState<ExecutionProfile | null>(null);

  async function submit() {
    if (!name.trim() || !hostType) {
      push("err", "请填写名称并选择执行器");
      return;
    }
    if (budget < 1 || budget > maxBudget) {
      push("err", `预算必须是 1–${maxBudget}（统一预算规则）`);
      return;
    }
    setBusy(true);
    try {
      await api.e3CreateExecutionProfile({
        name: name.trim(),
        host_type: hostType,
        provider_connection_id: connectionId || undefined,
        provider_type: providerType || undefined,
        model: model || undefined,
        max_model_requests: budget,
      });
      push("ok", "执行方案已创建（v1）");
      setName("");
      setModel("");
      setConnectionId("");
      reload();
    } catch (err) {
      push("err", err instanceof Error ? err.message : "创建失败");
    } finally {
      setBusy(false);
    }
  }

  function openEdit(profile: ExecutionProfile) {
    setEditing(profile);
    setEditName(profile.name);
    setEditModel(profile.model);
    setEditBudget(profile.max_model_requests);
    setEditEnabled(profile.enabled ?? true);
    setEditRefs([]);
    api
      .e3ProfileReferences(profile.profile_id)
      .then((refs) => setEditRefs(refs.referenced_by_tasks))
      .catch(() => setEditRefs([]));
  }

  async function submitEdit() {
    if (!editing) return;
    if (editBudget < 1 || editBudget > maxBudget) {
      push("err", `预算必须是 1–${maxBudget}（统一预算规则）`);
      return;
    }
    setBusy(true);
    try {
      const { profile } = await api.e3UpdateExecutionProfile(editing.profile_id, {
        name: editName.trim(),
        model: editModel.trim() || undefined,
        max_model_requests: editBudget,
        enabled: editEnabled,
      });
      push("ok", `执行方案已更新（v${profile.version ?? "?"}）`);
      setEditing(null);
      reload();
    } catch (err) {
      push("err", err instanceof Error ? err.message : "更新失败");
    } finally {
      setBusy(false);
    }
  }

  async function toggleEnabled(profile: ExecutionProfile) {
    try {
      await api.e3SetProfileEnabled(profile.profile_id, !(profile.enabled ?? true));
      reload();
    } catch (err) {
      push("err", err instanceof Error ? err.message : "切换失败");
    }
  }

  async function copyProfile(profile: ExecutionProfile) {
    try {
      const { profile: clone } = await api.e3CopyExecutionProfile(profile.profile_id);
      push("ok", `已复制为：${clone.name}（v1）`);
      reload();
    } catch (err) {
      push("err", err instanceof Error ? err.message : "复制失败");
    }
  }

  async function confirmDelete() {
    if (!deleteTarget) return;
    setBusy(true);
    try {
      await api.e3DeleteExecutionProfile(deleteTarget.profile_id);
      push("ok", "执行方案已删除");
      setDeleteTarget(null);
      reload();
    } catch (err) {
      push("err", err instanceof Error ? err.message : "删除失败");
    } finally {
      setBusy(false);
    }
  }

  async function togglePreview(profileId: string) {
    setPreview((current) => {
      const next = { ...current };
      delete next[profileId];
      return next;
    });
    if (!preview[profileId]) {
      try {
        const source = await api.e3EffectiveSource(profileId);
        setPreview((current) => ({ ...current, [profileId]: source }));
      } catch {
        /* preview is best-effort */
      }
    }
  }

  return (
    <div>
      <h1 className="page-title">执行方案</h1>
      <p className="page-subtitle">Execution Profile · 执行器 + 模型来源 + 预算的组合配置（可编辑 + 版本化）</p>

      <ModuleGuide
        title="一次任务实际怎么跑？"
        when="需要固定一种「执行器 + 模型来源 + 预算」组合并在任务中复用时"
        affects="任务启动时的执行器选择、模型注入方式、预算与权限"
        beginner="选择执行器；若希望 AES 指定模型服务，先到「模型服务」创建连接，再在此选择该连接。预算上限为统一规则（当前 {maxBudget}）。"
      >
        <p>
          执行方案可查看、编辑、复制、启用/禁用、删除，并显示版本与更新时间。
          任务启动时会<b>固化配置快照</b>：之后修改方案不影响正在执行或历史任务，新任务使用新版本。
          修改已被任务引用的方案会提示影响范围。
        </p>
      </ModuleGuide>

      {error && <ErrorBanner message={error} />}

      <Card title="新建执行方案" className="mb-4">
        <div className="field">
          <label htmlFor="xp-name">名称</label>
          <input id="xp-name" className="input" value={name} onChange={(e) => setName(e.target.value)} />
        </div>
        <div className="field">
          <label htmlFor="xp-host">执行器</label>
          <select id="xp-host" className="select" value={hostType} onChange={(e) => setHostType(e.target.value)}>
            {hosts.data?.hosts.map((host) => (
              <option key={host.host_type} value={host.host_type}>
                {host.host_type}
              </option>
            ))}
          </select>
        </div>
        <div className="field">
          <label htmlFor="xp-conn">模型服务连接（选择后 AES 指定模型服务）</label>
          <select
            id="xp-conn"
            className="select"
            value={connectionId}
            onChange={(e) => {
              setConnectionId(e.target.value);
              if (e.target.value) setProviderType("");
            }}
          >
            <option value="">Host 自行管理模型（不指定模型服务）</option>
            {connections.data?.connections.map((conn) => (
              <option key={conn.connection_id} value={conn.connection_id}>
                {conn.name}（{conn.model || "未填模型"}）{conn.enabled ? "" : " · 已禁用"}
              </option>
            ))}
          </select>
        </div>
        <div className="field">
          <label htmlFor="xp-model">模型（可选，覆盖连接默认模型）</label>
          <input id="xp-model" className="input" value={model} onChange={(e) => setModel(e.target.value)} />
        </div>
        <div className="field">
          <label htmlFor="xp-budget">模型请求预算（1–{maxBudget}，统一规则）</label>
          <input
            id="xp-budget"
            type="number"
            min={1}
            max={maxBudget}
            className="input"
            value={budget}
            onChange={(e) => setBudget(Number(e.target.value) || 1)}
          />
          {budget > maxBudget && <p className="hint" style={{ color: "var(--err)" }}>超过统一预算上限 {maxBudget}，保存会被拒绝。</p>}
        </div>
        <div className="actions">
          <button className="btn btn-primary" onClick={() => void submit()} disabled={busy}>
            {busy ? "创建中…" : "创建执行方案"}
          </button>
        </div>
      </Card>

      {loading && !data && <Loading />}
      {!loading && !error && data && (
        <div className="grid">
          {data.profiles.map((profile: ExecutionProfile) => {
            const mode = controlModeMeta(profile.provider_control_mode);
            return (
              <Card key={profile.profile_id} title={profile.name}>
                <p className="muted" style={{ marginBottom: "0.5rem" }}>
                  v{profile.version ?? 1}
                  {profile.updated_at ? ` · 更新于 ${formatDate(profile.updated_at)}` : ""}{" "}
                  {profile.enabled === false ? <Badge label="已禁用" tone="dim" /> : <Badge label="已启用" tone="ok" />}
                </p>
                <dl className="kv">
                  <dt>执行器</dt>
                  <dd>{profile.host_type}</dd>
                  <dt>模型来源</dt>
                  <dd>{mode.label}</dd>
                  <dt>模型</dt>
                  <dd>{profile.model || "—"}</dd>
                  <dt>预算</dt>
                  <dd>{profile.max_model_requests} 请求</dd>
                </dl>
                <p className="hint" style={{ marginTop: "0.5rem" }}>{mode.desc}</p>
                <div className="actions" style={{ margin: "0.5rem 0 0" }}>
                  <button className="btn btn-sm btn-secondary" onClick={() => openEdit(profile)}>编辑</button>
                  <button className="btn btn-sm btn-secondary" onClick={() => void copyProfile(profile)}>复制</button>
                  <button className="btn btn-sm btn-ghost" onClick={() => void toggleEnabled(profile)}>
                    {profile.enabled === false ? "启用" : "禁用"}
                  </button>
                  <button className="btn btn-sm btn-danger" onClick={() => setDeleteTarget(profile)}>删除</button>
                  <button className="btn btn-sm btn-secondary" onClick={() => void togglePreview(profile.profile_id)}>
                    {preview[profile.profile_id] ? "收起生效配置" : "查看生效配置"}
                  </button>
                </div>
                {preview[profile.profile_id] && <EffectivePreview source={preview[profile.profile_id]} />}
              </Card>
            );
          })}
        </div>
      )}

      {/* -------- 编辑（版本 +1，引用影响提示） -------- */}
      {editing && (
        <Dialog
          title={`编辑执行方案：${editing.name}`}
          onCancel={() => setEditing(null)}
          onConfirm={() => void submitEdit()}
          confirmLabel={busy ? "保存中…" : "保存（版本 +1）"}
          busy={busy}
        >
          <div className="field">
            <label>名称</label>
            <input className="input" value={editName} onChange={(e) => setEditName(e.target.value)} />
          </div>
          <div className="field">
            <label>模型（可选）</label>
            <input className="input" value={editModel} onChange={(e) => setEditModel(e.target.value)} />
          </div>
          <div className="field">
            <label>预算（1–{maxBudget}）</label>
            <input
              type="number"
              min={1}
              max={maxBudget}
              className="input"
              value={editBudget}
              onChange={(e) => setEditBudget(Number(e.target.value) || 1)}
            />
          </div>
          <label className="field" style={{ display: "block" }}>
            <input type="checkbox" checked={editEnabled} onChange={(e) => setEditEnabled(e.target.checked)} style={{ marginRight: "0.4rem" }} />
            启用该执行方案
          </label>
          {editRefs.length > 0 && (
            <p className="hint">
              ⚠ 该方案被 {editRefs.length} 个任务引用（{editRefs.slice(0, 5).map((r) => r.task_id).join("、")}）。
              这些任务已固化配置快照，不会受本次修改影响；新任务将使用新版本。
            </p>
          )}
        </Dialog>
      )}

      {/* -------- 删除（引用检查） -------- */}
      {deleteTarget && (
        <Dialog
          title="删除执行方案"
          danger
          onCancel={() => setDeleteTarget(null)}
          onConfirm={() => void confirmDelete()}
          confirmLabel={busy ? "删除中…" : "确认删除"}
          busy={busy}
        >
          <p>确认删除「{deleteTarget.name}」（v{deleteTarget.version ?? 1}）？</p>
          <p className="muted">已被任务引用的方案无法删除（会返回引用提示）。已固化的任务快照不受影响。</p>
        </Dialog>
      )}

      <ToastStack items={items} onRemove={remove} />
    </div>
  );
}

function EffectivePreview({ source }: { source: EffectiveSource }) {
  return (
    <div className="effective-preview">
      <h4>最终生效配置预览</h4>
      <dl className="kv">
        <dt>执行器</dt>
        <dd>{source.host_type}</dd>
        <dt>模型来源</dt>
        <dd>{source.model_source}</dd>
        <dt>模型服务</dt>
        <dd>{source.connection_name || "—"}</dd>
        <dt>模型名称</dt>
        <dd>{source.model || "—"}</dd>
        <dt>预算</dt>
        <dd>
          {source.max_model_requests} 请求 · {source.allow_paid_overage ? "允许超额" : "禁止超额"}
        </dd>
      </dl>
    </div>
  );
}
