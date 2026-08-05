import { useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api/client";
import { useApi, useToast } from "../lib/hooks";
import {
  auditStatusMeta,
  formatDate,
  workspaceStatusMeta,
} from "../lib/status";
import {
  Badge,
  Card,
  EmptyState,
  ErrorBanner,
  Loading,
  ToastStack,
} from "../components/ui";

export function Dashboard() {
  const { data, loading, error, reload } = useApi(() => api.dashboard(), []);
  const { items, push, remove } = useToast();
  const [initBusy, setInitBusy] = useState(false);

  async function initializeWorkspace() {
    setInitBusy(true);
    try {
      await api.setupRun();
      push("ok", "工作区初始化完成");
      reload();
    } catch (err) {
      push("err", err instanceof Error ? err.message : "初始化失败");
    } finally {
      setInitBusy(false);
    }
  }

  return (
    <div>
      <h1 className="page-title">首页</h1>
      <p className="page-subtitle">AES Lab 本地工作区状态与常用操作</p>

      {error && <ErrorBanner message={error} />}
      {loading && !data && <Loading />}
      {!loading && !error && data && (
        <>
          {data.workspace_status === "SETUP_REQUIRED" && (
            <div className="info-banner mb-4">
              工作区尚未初始化。点击“初始化工作区”完成首次设置（创建本地数据库与
              内置标准）。
              <div className="mt-2">
                <button
                  className="btn btn-primary"
                  onClick={initializeWorkspace}
                  disabled={initBusy}
                >
                  {initBusy ? "初始化中…" : "初始化工作区"}
                </button>
              </div>
            </div>
          )}

          <div className="grid">
            <div className="stat-card">
              <p className="stat-value">
                <Badge
                  label={workspaceStatusMeta(data.workspace_status).label}
                  tone={workspaceStatusMeta(data.workspace_status).tone}
                />
              </p>
              <p className="stat-label">工作区状态</p>
            </div>
            <div className="stat-card">
              <p className="stat-value">{data.project_count}</p>
              <p className="stat-label">项目数</p>
            </div>
            <div className="stat-card">
              <p className="stat-value">{data.pending_reviews}</p>
              <p className="stat-label">待审查项</p>
            </div>
            <div className="stat-card">
              <p className="stat-value">{data.service_status}</p>
              <p className="stat-label">服务状态</p>
            </div>
          </div>

          <Card title="产品与工作区">
            <dl className="kv">
              <dt>产品版本</dt>
              <dd>{data.product_version}</dd>
              <dt>工作区路径</dt>
              <dd className="mono">{data.workspace_path}</dd>
              <dt>数据目录</dt>
              <dd className="mono">{data.data_directory}</dd>
              <dt>日志目录</dt>
              <dd className="mono">{data.log_directory}</dd>
              <dt>启动日志</dt>
              <dd className="mono">{data.launcher_log_path}</dd>
              <dt>后端日志</dt>
              <dd className="mono">{data.backend_log_path}</dd>
            </dl>
          </Card>

          <div className="actions">
            {data.project_count === 0 ? (
              <Link className="btn btn-primary" to="/welcome">
                开始首次引导
              </Link>
            ) : (
              <Link className="btn btn-primary" to="/projects/import">
                导入项目
              </Link>
            )}
            {data.project_count > 0 && (
              <Link className="btn btn-secondary" to="/projects">
                运行第一次 Audit
              </Link>
            )}
            {data.pending_reviews > 0 && (
              <Link className="btn btn-ghost" to="/audits">
                查看待审查项
              </Link>
            )}
            <Link className="btn btn-secondary" to="/settings">
              打开诊断信息
            </Link>
          </div>

          <h2 className="section-title">最近审计</h2>
          {data.recent_audits.length === 0 ? (
            <EmptyState title="还没有审计记录" icon="🔍">
              <p className="muted">导入项目后即可发起第一次 Audit。</p>
            </EmptyState>
          ) : (
            <div className="table-wrap">
              <table className="data">
                <thead>
                  <tr>
                    <th>审计 ID</th>
                    <th>时间</th>
                    <th>状态</th>
                  </tr>
                </thead>
                <tbody>
                  {data.recent_audits.map((audit) => (
                    <tr key={audit.audit_id}>
                      <td className="mono">
                        <Link className="link" to={`/audits/${audit.audit_id}`}>
                          {audit.audit_id}
                        </Link>
                      </td>
                      <td>{formatDate(audit.started_at)}</td>
                      <td>
                        <Badge
                          label={auditStatusMeta(audit.overall_status).label}
                          tone={auditStatusMeta(audit.overall_status).tone}
                        />
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </>
      )}
      <ToastStack items={items} onRemove={remove} />
    </div>
  );
}
