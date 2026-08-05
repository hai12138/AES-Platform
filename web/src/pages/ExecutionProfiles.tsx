import { useState } from "react";
import { api, type EffectiveSource, type ExecutionProfile } from "../api/client";
import { useApi, useToast } from "../lib/hooks";
import { Card, ErrorBanner, Loading, ModuleGuide, ToastStack } from "../components/ui";
import { controlModeMeta } from "../lib/status";

export function ExecutionProfiles() {
  const { data, loading, error, reload } = useApi(() => api.e3ExecutionProfiles(), []);
  const hosts = useApi(() => api.e3Hosts(), []);
  const connections = useApi(() => api.e3ModelServices(), []);
  const { items, push, remove } = useToast();

  const [name, setName] = useState("");
  const [hostType, setHostType] = useState("command");
  const [connectionId, setConnectionId] = useState("");
  const [providerType, setProviderType] = useState("");
  const [model, setModel] = useState("");
  const [budget, setBudget] = useState(20);
  const [busy, setBusy] = useState(false);
  const [preview, setPreview] = useState<Record<string, EffectiveSource>>({});

  async function submit() {
    if (!name.trim() || !hostType) {
      push("err", "请填写名称并选择执行器");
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
      push("ok", "执行方案已创建");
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
      <p className="page-subtitle">Execution Profile · 执行器 + 模型来源 + 预算的组合配置</p>

      <ModuleGuide
        title="一次任务实际怎么跑？"
        when="需要固定一种「执行器 + 模型来源 + 预算」组合并在任务中复用时"
        affects="任务启动时的执行器选择、模型注入方式、预算与权限"
        beginner="选择执行器；若希望 AES 指定模型服务，先到「模型服务」创建连接，再在此选择该连接。"
      >
        <p>
          执行方案解释三种 Provider 控制模式：
          <strong>AES 指定模型服务</strong>（AES_MANAGED）：AES 从所选模型服务连接解析地址、模型与密钥并注入执行器；
          <strong>Host 自行管理模型</strong>（HOST_MANAGED）：模型由 Coding Agent 执行器管理，AES 不注入；
          <strong>Host 固定模型</strong>（HOST_FIXED）：执行器的模型固定，AES 无法修改。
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
          <p className="hint">选择连接即使用 AES_MANAGED；连接被引用后删除会先检查引用关系。</p>
        </div>
        <div className="field">
          <label htmlFor="xp-model">模型（可选，覆盖连接默认模型）</label>
          <input
            id="xp-model"
            className="input"
            placeholder="留空则使用所选连接的模型"
            value={model}
            onChange={(e) => setModel(e.target.value)}
          />
        </div>
        <div className="field">
          <label htmlFor="xp-budget">模型请求预算（1–20）</label>
          <input
            id="xp-budget"
            type="number"
            min={1}
            max={20}
            className="input"
            value={budget}
            onChange={(e) => setBudget(Number(e.target.value) || 20)}
          />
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
                <p className="hint" style={{ marginTop: "0.5rem" }}>
                  {mode.desc}
                </p>
                <div className="actions" style={{ margin: "0.5rem 0 0" }}>
                  <button className="btn btn-sm btn-secondary" onClick={() => void togglePreview(profile.profile_id)}>
                    {preview[profile.profile_id] ? "收起最终生效配置" : "查看最终生效配置"}
                  </button>
                </div>
                {preview[profile.profile_id] && (
                  <EffectivePreview source={preview[profile.profile_id]} />
                )}
              </Card>
            );
          })}
        </div>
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
        <dt>接口类型</dt>
        <dd>{source.provider_type || "—"}</dd>
        <dt>连接配置</dt>
        <dd>{source.provider_profile || "—"}</dd>
        <dt>模型名称</dt>
        <dd>{source.model || "—"}</dd>
        <dt>服务地址</dt>
        <dd className="mono">{source.base_url || "—"}</dd>
        <dt>密钥</dt>
        <dd>{source.secret_masked || "—"}</dd>
        <dt>权限范围</dt>
        <dd>{source.applies_fields.join("、") || "无（Host 自行管理）"}</dd>
        <dt>预算</dt>
        <dd>
          {source.max_model_requests} 请求 · {source.allow_paid_overage ? "允许超额" : "禁止超额"}
        </dd>
      </dl>
    </div>
  );
}
