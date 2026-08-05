import { Link } from "react-router-dom";
import { api } from "../api/client";
import { useApi } from "../lib/hooks";
import { auditStatusMeta, formatDate } from "../lib/status";
import { Badge, EmptyState, ErrorBanner, Loading, ModuleGuide } from "../components/ui";

export function Audits() {
  const { data, loading, error } = useApi(() => api.listAudits(), []);

  return (
    <div>
      <h1 className="page-title">审计</h1>
      <p className="page-subtitle">全部审计记录与待处理审查</p>

      <ModuleGuide
        title="审计与审查"
        when="对项目执行标准检查、或处理需要人工确认的发现项时"
        affects="发现项的批准/拒绝，以及后续修复任务"
        beginner="发起审计后，在「审查」页逐条批准或拒绝；已批准的问题可一键创建修复任务草案。"
      >
        <p>
          审计按内置标准检查项目；状态为「待审查」（REVIEW_REQUIRED）的发现项需要你确认。
          审查只记录决策，不会自动修改代码或启动 Agent。
        </p>
      </ModuleGuide>

      {error && <ErrorBanner message={error} />}
      {loading && !data && <Loading />}
      {!loading && !error && data && (
        <>
          {data.audits.length === 0 ? (
            <EmptyState title="还没有审计记录" icon="🔍">
              <p className="muted">从项目详情页发起第一次 Audit。</p>
            </EmptyState>
          ) : (
            <div className="table-wrap">
              <table className="data">
                <thead>
                  <tr>
                    <th>审计 ID</th>
                    <th>项目</th>
                    <th>标准</th>
                    <th>状态</th>
                    <th>待审查</th>
                    <th>时间</th>
                    <th>操作</th>
                  </tr>
                </thead>
                <tbody>
                  {data.audits.map((audit) => {
                    const meta = auditStatusMeta(audit.overall_status);
                    return (
                      <tr key={audit.audit_id}>
                        <td className="mono">
                          <Link className="link" to={`/audits/${audit.audit_id}`}>
                            {audit.audit_id}
                          </Link>
                        </td>
                        <td className="mono">{audit.project_id.slice(0, 16)}</td>
                        <td>{audit.standard_release}</td>
                        <td>
                          <Badge label={meta.label} tone={meta.tone} />
                        </td>
                        <td>
                          {(audit.pending_review ?? 0) > 0 ? (
                            <Badge label={`${audit.pending_review}`} tone="warn" />
                          ) : (
                            <span className="faint">0</span>
                          )}
                        </td>
                        <td>{formatDate(audit.started_at)}</td>
                        <td>
                          <div className="actions" style={{ margin: 0 }}>
                            <Link
                              className="btn btn-sm btn-secondary"
                              to={`/audits/${audit.audit_id}`}
                            >
                              详情
                            </Link>
                            {(audit.pending_review ?? 0) > 0 && (
                              <Link
                                className="btn btn-sm btn-ghost"
                                to={`/audits/${audit.audit_id}/review`}
                              >
                                审查
                              </Link>
                            )}
                          </div>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}
        </>
      )}
    </div>
  );
}
