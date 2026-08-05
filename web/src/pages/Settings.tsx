import { api } from "../api/client";
import { useApi, useToast } from "../lib/hooks";
import { workspaceStatusMeta } from "../lib/status";
import {
  Badge,
  Card,
  ErrorBanner,
  InfoBanner,
  Loading,
  ToastStack,
} from "../components/ui";
import { Link } from "react-router-dom";

export function Settings() {
  const { data, loading, error, reload } = useApi(() => api.dashboard(), []);
  const { items, push, remove } = useToast();

  async function copyDiagnostics() {
    if (!data) return;
    const text = [
      `AES Lab 诊断信息`,
      `产品版本：${data.product_version}`,
      `服务状态：${data.service_status}`,
      `工作区状态：${data.workspace_status}`,
      `工作区：${data.workspace_path}`,
      `数据目录：${data.data_directory}`,
      `日志目录：${data.log_directory}`,
      `launcher.log：${data.launcher_log_path}`,
      `backend.log：${data.backend_log_path}`,
      `项目数：${data.project_count}`,
      `待审查：${data.pending_reviews}`,
    ].join("\n");
    try {
      await navigator.clipboard.writeText(text);
      push("ok", "诊断信息已复制到剪贴板");
    } catch {
      push("err", "无法复制，请手动选择文本");
    }
  }

  async function openLogs() {
    try {
      await api.openLogs();
    } catch (err) {
      push("err", err instanceof Error ? err.message : "无法打开日志目录");
    }
  }

  async function openWorkspace() {
    try {
      await api.openWorkspace();
    } catch (err) {
      push("err", err instanceof Error ? err.message : "无法打开工作区目录");
    }
  }

  if (loading && !data) return <Loading />;
  if (error) return <ErrorBanner message={error} />;
  if (!data) return <ErrorBanner message="无法读取设置" />;

  return (
    <div>
      <h1 className="page-title">设置与诊断</h1>
      <p className="page-subtitle">版本、目录、日志与服务状态</p>

      <Card title="服务">
        <dl className="kv">
          <dt>产品版本</dt>
          <dd>{data.product_version}</dd>
          <dt>服务地址</dt>
          <dd className="mono">{window.location.origin}</dd>
          <dt>服务状态</dt>
          <dd>
            <Badge
              label={data.service_status}
              tone={data.service_status === "OK" ? "ok" : "warn"}
            />
          </dd>
          <dt>Web 静态资源</dt>
          <dd>
            <Badge label="已加载" tone="ok" />
          </dd>
          <dt>工作区状态</dt>
          <dd>
            <Badge
              label={workspaceStatusMeta(data.workspace_status).label}
              tone={workspaceStatusMeta(data.workspace_status).tone}
            />
          </dd>
        </dl>
      </Card>

      <Card title="目录">
        <dl className="kv">
          <dt>工作区路径</dt>
          <dd className="mono">{data.workspace_path}</dd>
          <dt>数据目录</dt>
          <dd className="mono">{data.data_directory}</dd>
          <dt>日志目录</dt>
          <dd className="mono">{data.log_directory}</dd>
          <dt>launcher.log</dt>
          <dd className="mono">{data.launcher_log_path}</dd>
          <dt>backend.log</dt>
          <dd className="mono">{data.backend_log_path}</dd>
        </dl>
      </Card>

      <Card title="Agent Host 与 Model Provider">
        <p className="muted">
          Agent Host 与 Model Provider 通过通用适配器接入，请在各页面管理：
        </p>
        <div className="actions">
          <Link className="btn btn-secondary" to="/hosts">
            管理 Agent Hosts
          </Link>
          <Link className="btn btn-secondary" to="/providers">
            管理 Model Providers
          </Link>
          <Link className="btn btn-secondary" to="/execution-profiles">
            执行配置
          </Link>
        </div>
      </Card>

      <div className="actions">
        <button className="btn btn-secondary" onClick={() => void copyDiagnostics()}>
          复制诊断信息
        </button>
        <button className="btn btn-secondary" onClick={() => void openLogs()}>
          打开日志目录
        </button>
        <button className="btn btn-secondary" onClick={() => void openWorkspace()}>
          打开工作区目录
        </button>
        <button className="btn btn-ghost" onClick={reload}>
          重新检查服务
        </button>
      </div>

      <InfoBanner className="mt-4">
        受控代码任务执行（Agent Host + Model Provider）已通过通用适配器启用，
        可在“任务 / Hosts / Providers / 执行配置”页面使用。本页的 Audit 与
        Review 使用本地确定性校验器，不访问网络、不调用付费模型。
      </InfoBanner>
      <ToastStack items={items} onRemove={remove} />
    </div>
  );
}
