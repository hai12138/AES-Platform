import { useState } from "react";
import { api, type ExecutionProfile } from "../api/client";
import { useApi, useToast } from "../lib/hooks";
import { Badge, Card, ErrorBanner, Loading, ToastStack } from "../components/ui";

export function ExecutionProfiles() {
  const { data, loading, error, reload } = useApi(() => api.e3ExecutionProfiles(), []);
  const hosts = useApi(() => api.e3Hosts(), []);
  const providers = useApi(() => api.e3Providers(), []);
  const { items, push, remove } = useToast();
  const [name, setName] = useState("");
  const [hostType, setHostType] = useState("command");
  const [providerType, setProviderType] = useState("");
  const [model, setModel] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit() {
    if (!name.trim() || !hostType) {
      push("err", "请填写名称并选择 Host");
      return;
    }
    setBusy(true);
    try {
      await api.e3CreateExecutionProfile({
        name: name.trim(),
        host_type: hostType,
        provider_type: providerType || undefined,
        model: model || undefined,
      });
      push("ok", "执行配置已创建");
      setName("");
      setModel("");
      reload();
    } catch (err) {
      push("err", err instanceof Error ? err.message : "创建失败");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div>
      <h1 className="page-title">执行配置</h1>
      <p className="page-subtitle">Host + Provider + 模型的组合配置</p>

      {error && <ErrorBanner message={error} />}

      <Card title="新建执行配置" className="mb-4">
        <div className="field">
          <label htmlFor="xp-name">名称</label>
          <input id="xp-name" className="input" value={name} onChange={(e) => setName(e.target.value)} />
        </div>
        <div className="field">
          <label htmlFor="xp-host">Host</label>
          <select id="xp-host" className="select" value={hostType} onChange={(e) => setHostType(e.target.value)}>
            {hosts.data?.hosts.map((host) => (
              <option key={host.host_type} value={host.host_type}>
                {host.host_type}
              </option>
            ))}
          </select>
        </div>
        <div className="field">
          <label htmlFor="xp-provider">Provider（可选）</label>
          <select id="xp-provider" className="select" value={providerType} onChange={(e) => setProviderType(e.target.value)}>
            <option value="">Host 自行管理</option>
            {providers.data?.providers.map((provider) => (
              <option key={provider.provider_type} value={provider.provider_type}>
                {provider.provider_type}
              </option>
            ))}
          </select>
          <p className="hint">Host 不支持外部 Provider 时，AES 会说明原因。</p>
        </div>
        <div className="field">
          <label htmlFor="xp-model">模型（可选）</label>
          <input id="xp-model" className="input" value={model} onChange={(e) => setModel(e.target.value)} />
        </div>
        <div className="actions">
          <button className="btn btn-primary" onClick={() => void submit()} disabled={busy}>
            {busy ? "创建中…" : "创建执行配置"}
          </button>
        </div>
      </Card>

      {loading && !data && <Loading />}
      {!loading && !error && data && (
        <div className="grid">
          {data.profiles.map((profile: ExecutionProfile) => (
            <Card key={profile.profile_id} title={profile.name}>
              <dl className="kv">
                <dt>Host</dt>
                <dd>{profile.host_type}</dd>
                <dt>Provider</dt>
                <dd>{profile.provider_type || "Host 管理"}</dd>
                <dt>模型</dt>
                <dd>{profile.model || "—"}</dd>
                <dt>控制模式</dt>
                <dd>
                  <Badge label={profile.provider_control_mode} tone="info" />
                </dd>
                <dt>预算</dt>
                <dd>{profile.max_model_requests}</dd>
              </dl>
            </Card>
          ))}
        </div>
      )}
      <ToastStack items={items} onRemove={remove} />
    </div>
  );
}
