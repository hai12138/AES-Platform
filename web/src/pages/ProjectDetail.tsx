import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api } from "../api/client";
import { useApi, useToast } from "../lib/hooks";
import { auditStatusMeta, formatDate } from "../lib/status";
import {
  Badge,
  Card,
  Dialog,
  ErrorBanner,
  Loading,
  ToastStack,
} from "../components/ui";

export function ProjectDetail() {
  const { projectId = "" } = useParams();
  const { data, loading, error, reload } = useApi(
    () => api.getProject(projectId),
    [projectId],
  );
  const { items, push, remove } = useToast();
  const [auditBusy, setAuditBusy] = useState(false);
  const [removing, setRemoving] = useState(false);

  async function runAudit() {
    setAuditBusy(true);
    try {
      const { audit } = await api.createAudit(projectId);
      push("ok", "审计已完成");
      window.location.assign(`/audits/${audit.audit_id}`);
    } catch (err) {
      push("err", err instanceof Error ? err.message : "审计失败");
    } finally {
      setAuditBusy(false);
    }
  }

  async function confirmRemove() {
    try {
      await api.removeProject(projectId);
      push("ok", "已移除项目记录");
      window.location.assign("/projects");
    } catch (err) {
      push("err", err instanceof Error ? err.message : "移除失败");
    } finally {
      setRemoving(false);
    }
  }

  if (loading && !data) return <Loading />;
  if (error) return <ErrorBanner message={error} />;
  if (!data) return <ErrorBanner message="项目不存在" />;

  const project = data.project;
  const lastAuditMeta = project.last_audit
    ? auditStatusMeta(project.last_audit.overall_status)
    : null;

  return (
    <div>
      <h1 className="page-title">{project.name}</h1>
      <p className="page-subtitle">
        <Link className="link" to="/projects">
          ← 返回项目列表
        </Link>
      </p>

      <Card>
        <dl className="kv">
          <dt>项目 ID</dt>
          <dd className="mono">{project.project_id}</dd>
          <dt>路径</dt>
          <dd className="mono">{project.path || "—"}</dd>
          <dt>检测技术栈</dt>
          <dd>{project.detected_stack || "—"}</dd>
          <dt>Git 分支</dt>
          <dd>
            {project.git_branch ? (
              <>
                <span className="mono">{project.git_branch}</span>{" "}
                {project.git_dirty ? (
                  <Badge label="有未提交改动" tone="warn" />
                ) : (
                  <Badge label="干净" tone="ok" />
                )}
              </>
            ) : (
              <span className="faint">不是 Git 仓库</span>
            )}
          </dd>
          <dt>导入时间</dt>
          <dd>{formatDate(project.imported_at)}</dd>
          <dt>最近审计</dt>
          <dd>
            {project.last_audit ? (
              <Link className="link" to={`/audits/${project.last_audit.audit_id}`}>
                {project.last_audit.audit_id}
              </Link>
            ) : (
              <span className="faint">尚未审计</span>
            )}{" "}
            {lastAuditMeta && <Badge label={lastAuditMeta.label} tone={lastAuditMeta.tone} />}
          </dd>
          <dt>待审查</dt>
          <dd>
            {project.pending_review > 0 ? (
              <Badge label={`${project.pending_review} 项`} tone="warn" />
            ) : (
              <span className="faint">0</span>
            )}
          </dd>
        </dl>
      </Card>

      <div className="actions">
        <button className="btn btn-primary" onClick={() => void runAudit()} disabled={auditBusy}>
          {auditBusy ? "审计运行中…" : "运行 Audit"}
        </button>
        {project.last_audit && (
          <Link className="btn btn-secondary" to={`/audits/${project.last_audit.audit_id}`}>
            查看最近审计
          </Link>
        )}
        {project.pending_review > 0 && project.last_audit && (
          <Link
            className="btn btn-ghost"
            to={`/audits/${project.last_audit.audit_id}/review`}
          >
            处理待审查项
          </Link>
        )}
        <button className="btn btn-secondary" onClick={() => reload()}>
          刷新项目状态
        </button>
        <button
          className="btn btn-secondary"
          onClick={() => {
            void api
              .openProject(projectId)
              .catch((err: Error) => push("err", err.message || "无法打开目录"));
          }}
        >
          打开项目目录
        </button>
        <button className="btn btn-danger" onClick={() => setRemoving(true)}>
          移除项目记录
        </button>
      </div>

      {removing && (
        <Dialog
          title="移除项目记录"
          danger
          onCancel={() => setRemoving(false)}
          onConfirm={() => void confirmRemove()}
          confirmLabel="移除记录"
        >
          <p>将移除该项目及其审计/审查数据。不会修改你的源码目录。</p>
        </Dialog>
      )}
      <ToastStack items={items} onRemove={remove} />
    </div>
  );
}
