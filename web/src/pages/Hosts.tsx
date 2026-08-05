import { useState } from "react";
import { api } from "../api/client";
import { useApi, useToast } from "../lib/hooks";
import { Badge, Card, ErrorBanner, Loading, ModuleGuide, ToastStack } from "../components/ui";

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
      <h1 className="page-title">Coding Agent 执行器</h1>
      <p className="page-subtitle">Agent Host · 谁接收任务并修改代码</p>

      <ModuleGuide
        title="谁负责编码？"
        when="首次使用前检测本机已安装的执行器"
        affects="执行方案的执行器选择、任务运行、模型注入（若执行器支持 Provider 注入）"
        beginner="逐个点击「检测」，确认你准备使用的执行器已安装；再在「执行方案」中选用。"
      >
        <p>
          Coding Agent 执行器（Agent Host）接收 AES 下发的任务并修改业务代码。不同的执行器能力不同：
          是否支持结构化事件、是否自己管理模型（<strong>模型由 Coding Agent 执行器管理</strong>）等。
          若执行器自己管理模型，你无需为它配置模型服务。
        </p>
      </ModuleGuide>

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
