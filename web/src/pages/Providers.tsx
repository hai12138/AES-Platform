import { useState } from "react";
import { api, type ProviderTestResult } from "../api/client";
import { useApi, useToast } from "../lib/hooks";
import { Badge, Card, ErrorBanner, Loading, ToastStack } from "../components/ui";

export function Providers() {
  const providers = useApi(() => api.e3Providers(), []);
  const profiles = useApi(() => api.e3Profiles(), []);
  const { items, push, remove } = useToast();
  const [providerType, setProviderType] = useState("openai-compatible");
  const [profileId, setProfileId] = useState("custom-openai");
  const [baseUrl, setBaseUrl] = useState("");
  const [model, setModel] = useState("");
  const [apiKey, setApiKey] = useState("");
  const [testResult, setTestResult] = useState<ProviderTestResult | null>(null);
  const [busy, setBusy] = useState("");

  async function save() {
    setBusy("save");
    try {
      await api.e3ProviderConfig({
        provider_type: providerType,
        profile_id: profileId,
        base_url: baseUrl,
        model,
        api_key: apiKey || undefined,
        use_env_key: !apiKey,
      });
      push("ok", "Provider 配置已保存");
      setApiKey("");
      providers.reload();
    } catch (err) {
      push("err", err instanceof Error ? err.message : "保存失败");
    } finally {
      setBusy("");
    }
  }

  async function test() {
    setBusy("test");
    setTestResult(null);
    try {
      setTestResult(await api.e3ProviderTest(providerType));
    } catch (err) {
      setTestResult({ success: false, provider: providerType, requested_model: model, reported_model: "", base_url_host: "", latency_ms: 0, request_id: "", error_category: "", error: err instanceof Error ? err.message : "连接测试失败" });
    } finally {
      setBusy("");
    }
  }

  async function removeConfig() {
    setBusy("remove");
    try {
      await api.e3ProviderRemove(providerType);
      push("ok", "已移除 Provider 配置");
      providers.reload();
    } catch (err) {
      push("err", err instanceof Error ? err.message : "移除失败");
    } finally {
      setBusy("");
    }
  }

  return (
    <div>
      <h1 className="page-title">Model Providers</h1>
      <p className="page-subtitle">Provider 适配器、Profile 与连接测试</p>

      {providers.error && <ErrorBanner message={providers.error} />}
      {providers.loading && !providers.data && <Loading />}

      <div className="grid">
        {providers.data?.providers.map((provider) => (
          <Card key={provider.provider_type} title={provider.provider_type}>
            <p className="muted">
              <Badge label="已注册" tone="info" />
            </p>
            <div className="actions" style={{ margin: "0.5rem 0 0" }}>
              <button className="btn btn-sm btn-secondary" onClick={() => { setProviderType(provider.provider_type); }}>
                配置此 Provider
              </button>
            </div>
          </Card>
        ))}
      </div>

      <Card title={`配置 Provider：${providerType}`} className="mt-4">
        {profiles.data && (
          <div className="field">
            <label htmlFor="provider-profile">Profile（服务商模板）</label>
            <select id="provider-profile" className="select" value={profileId} onChange={(e) => setProfileId(e.target.value)}>
              {profiles.data.profiles.map((profile) => (
                <option key={profile.profile_id} value={profile.profile_id}>
                  {profile.display_name}（{profile.adapter_type}）
                </option>
              ))}
            </select>
            <p className="hint">Xiaomi MiMo 是一个 Provider Profile，不是平台唯一模型。</p>
          </div>
        )}
        <div className="field">
          <label htmlFor="provider-base-url">Base URL</label>
          <input id="provider-base-url" className="input" placeholder={["https:", "//api.example.com"].join("")} value={baseUrl} onChange={(e) => setBaseUrl(e.target.value)} />
        </div>
        <div className="field">
          <label htmlFor="provider-model">模型 ID</label>
          <input id="provider-model" className="input" value={model} onChange={(e) => setModel(e.target.value)} />
        </div>
        <div className="field">
          <label htmlFor="provider-key">API Key（仅本次会话内存，不写入仓库）</label>
          <input id="provider-key" type="password" className="input" value={apiKey} placeholder="留空则使用环境变量" onChange={(e) => setApiKey(e.target.value)} />
        </div>
        <div className="actions">
          <button className="btn btn-primary" onClick={() => void save()} disabled={busy === "save"}>
            {busy === "save" ? "保存中…" : "保存配置"}
          </button>
          <button className="btn btn-secondary" onClick={() => void test()} disabled={busy === "test"}>
            {busy === "test" ? "测试中…" : "测试连接"}
          </button>
          <button className="btn btn-ghost" onClick={() => void removeConfig()} disabled={busy === "remove"}>
            移除配置
          </button>
        </div>
        {testResult && (
          <div className="finding mt-4">
            <p>
              <Badge label={testResult.success ? "连接成功" : "连接失败"} tone={testResult.success ? "ok" : "err"} />{" "}
              {testResult.requested_model} → {testResult.reported_model}
            </p>
            <p className="muted">
              host={testResult.base_url_host} · {testResult.latency_ms}ms
              {testResult.request_id && ` · ${testResult.request_id}`}
            </p>
            {testResult.error && <p className="muted">{testResult.error}</p>}
          </div>
        )}
      </Card>
      <ToastStack items={items} onRemove={remove} />
    </div>
  );
}
