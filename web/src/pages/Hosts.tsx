import { useState } from "react";
import { api } from "../api/client";
import { useApi, useToast } from "../lib/hooks";
import { Badge, Card, ErrorBanner, Loading, ToastStack } from "../components/ui";

export function Hosts() {
  const { data, loading, error, reload } = useApi(() => api.e3Hosts(), []);
  const { items, push, remove } = useToast();
  const [busy, setBusy] = useState("");

  async function detect(hostType: string) {
    setBusy(hostType);
    try {
      const { host } = await api.e3HostDetect(hostType);
      push(host.detected ? "ok" : "err", host.detected ? `${hostType} 已检测：${host.version || "—"}` : `${hostType} 未安装`);
      reload();
    } catch (err) {
      push("err", err instanceof Error ? err.message : "检测失败");
    } finally {
      setBusy("");
    }
  }

  async function test(hostType: string) {
    setBusy(hostType);
    try {
      const result = await api.e3HostTest(hostType);
      push(result.success ? "ok" : "err", result.success ? `${hostType} 可用` : "测试失败");
    } catch (err) {
      push("err", err instanceof Error ? err.message : "测试失败");
    } finally {
      setBusy("");
    }
  }

  return (
    <div>
      <h1 className="page-title">Agent Hosts</h1>
      <p className="page-subtitle">已注册的 Agent Host 适配器与能力</p>

      {error && <ErrorBanner message={error} />}
      {loading && !data && <Loading />}
      {!loading && !error && data && (
        <div className="grid">
          {data.hosts.map((host) => {
            const caps = host.capabilities;
            const capLabels = Object.entries(caps)
              .filter(([, value]) => value)
              .map(([key]) => key);
            return (
              <Card key={host.host_type} title={host.host_type}>
                <p className="muted">
                  <Badge label={capLabels.length ? "支持结构化事件" : "基础 CLI"} tone="info" />
                </p>
                <p className="muted">能力：{capLabels.slice(0, 6).join("、") || "—"}</p>
                <div className="actions" style={{ margin: "0.5rem 0 0" }}>
                  <button className="btn btn-sm btn-secondary" onClick={() => void detect(host.host_type)} disabled={busy === host.host_type}>
                    {busy === host.host_type ? "检测中…" : "检测"}
                  </button>
                  <button className="btn btn-sm btn-ghost" onClick={() => void test(host.host_type)} disabled={busy === host.host_type}>
                    测试
                  </button>
                </div>
              </Card>
            );
          })}
        </div>
      )}
      <ToastStack items={items} onRemove={remove} />
    </div>
  );
}
