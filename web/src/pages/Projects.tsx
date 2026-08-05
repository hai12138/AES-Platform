import { useState } from "react";
import { Link } from "react-router-dom";
import { api, type Project } from "../api/client";
import { useApi, useToast } from "../lib/hooks";
import { auditStatusMeta, formatDate } from "../lib/status";
import {
  Badge,
  Dialog,
  EmptyState,
  ErrorBanner,
  Loading,
  ModuleGuide,
  ToastStack,
} from "../components/ui";

export function Projects() {
  const { data, loading, error, reload } = useApi(() => api.listProjects(), []);
  const { items, push, remove } = useToast();
  const [removing, setRemoving] = useState<Project | null>(null);
  const [removeBusy, setRemoveBusy] = useState(false);

  async function confirmRemove() {
    if (!removing) return;
    setRemoveBusy(true);
    try {
      await api.removeProject(removing.project_id);
      push("ok", `已移除项目记录：${removing.name}`);
      setRemoving(null);
      reload();
    } catch (err) {
      push("err", err instanceof Error ? err.message : "移除失败");
    } finally {
      setRemoveBusy(false);
    }
  }

  return (
    <div>
      <h1 className="page-title">项目</h1>
      <p className="page-subtitle">已导入的项目与最近的审计状态</p>

      <ModuleGuide
        title="项目管理"
        when="导入已有项目、查看项目状态或发起审计时"
        affects="项目审计、修复任务与审查流程"
        beginner="导入项目后，在项目详情发起审计；对需人工确认的问题在「审查」页处理。"
      >
        <p>
          项目是 AES 治理闭环的载体：每个项目可发起审计，审计发现问题进入审查，
          已批准的发现项可汇总为修复任务交给 Coding Agent 执行。
        </p>
      </ModuleGuide>

      {error && <ErrorBanner message={error} />}
      {loading && !data && <Loading />}
      {!loading && !error && data && (
        <>
          <div className="actions">
            <Link className="btn btn-primary" to="/projects/create">
              创建新项目
            </Link>
            <Link className="btn btn-secondary" to="/projects/import">
              导入已有项目
            </Link>
          </div>

          {data.projects.length === 0 ? (
            <EmptyState title="还没有任何项目" icon="📁">
              <p className="muted">
                用自然语言创建新项目，或导入一个本地项目目录，开始 Audit 与 Review。
              </p>
              <p className="mt-2">
                <Link className="btn btn-primary" to="/projects/create">
                  创建新项目
                </Link>{" "}
                <Link className="btn btn-secondary" to="/projects/import">
                  导入项目
                </Link>
              </p>
            </EmptyState>
          ) : (
            <div className="table-wrap">
              <table className="data">
                <thead>
                  <tr>
                    <th>名称</th>
                    <th>路径</th>
                    <th>技术栈</th>
                    <th>最近审计</th>
                    <th>待审查</th>
                    <th>导入时间</th>
                    <th>操作</th>
                  </tr>
                </thead>
                <tbody>
                  {data.projects.map((project) => (
                    <tr key={project.project_id}>
                      <td>
                        <Link className="link" to={`/projects/${project.project_id}`}>
                          {project.name}
                        </Link>
                      </td>
                      <td className="mono" title={project.path}>
                        {project.path || "—"}
                      </td>
                      <td>{project.detected_stack || "—"}</td>
                      <td>
                        {project.last_audit ? (
                          <>
                            <span className="mono">
                              {project.last_audit.audit_id.slice(0, 16)}
                            </span>{" "}
                            <Badge
                              label={auditStatusMeta(project.last_audit.overall_status).label}
                              tone={auditStatusMeta(project.last_audit.overall_status).tone}
                            />
                          </>
                        ) : (
                          <span className="faint">—</span>
                        )}
                      </td>
                      <td>
                        {project.pending_review > 0 ? (
                          <Badge label={`${project.pending_review}`} tone="warn" />
                        ) : (
                          <span className="faint">0</span>
                        )}
                      </td>
                      <td>{formatDate(project.imported_at)}</td>
                      <td>
                        <div className="actions" style={{ margin: 0 }}>
                          <Link
                            className="btn btn-sm btn-secondary"
                            to={`/projects/${project.project_id}`}
                          >
                            详情
                          </Link>
                          <button
                            className="btn btn-sm btn-ghost"
                            onClick={() => setRemoving(project)}
                          >
                            移除
                          </button>
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </>
      )}

      {removing && (
        <Dialog
          title="移除项目记录"
          danger
          busy={removeBusy}
          onCancel={() => setRemoving(null)}
          onConfirm={confirmRemove}
          confirmLabel="移除记录"
        >
          <p>
            将移除项目 <strong>{removing.name}</strong> 的本地记录（及其审计与审查
            数据）。
          </p>
          <p className="muted">不会删除、移动或修改你的源码目录。</p>
        </Dialog>
      )}
      <ToastStack items={items} onRemove={remove} />
    </div>
  );
}
