import { Link, useParams } from "react-router-dom";
import { api, type Finding } from "../api/client";
import { useApi } from "../lib/hooks";
import {
  auditStatusMeta,
  findingStatusMeta,
  formatDate,
  formatLineRange,
  requiresAction,
  REVIEW_REQUIRED_EXPLANATION,
  severityTone,
} from "../lib/status";
import { Badge, Card, EmptyState, ErrorBanner, InfoBanner, Loading } from "../components/ui";

function severityBreakdown(findings: Finding[]): Array<{ severity: string; count: number }> {
  const order = ["CRITICAL", "HIGH", "MEDIUM", "LOW", "INFO"];
  const counts = new Map<string, number>();
  for (const finding of findings) {
    counts.set(finding.severity, (counts.get(finding.severity) ?? 0) + 1);
  }
  return order
    .filter((severity) => (counts.get(severity) ?? 0) > 0)
    .map((severity) => ({ severity, count: counts.get(severity) ?? 0 }));
}

export function AuditDetail() {
  const { auditId = "" } = useParams();
  const { data, loading, error } = useApi(() => api.getAudit(auditId), [auditId]);

  if (loading && !data) return <Loading />;
  if (error) return <ErrorBanner message={error} />;
  if (!data) return <ErrorBanner message="审计不存在" />;

  const audit = data.audit;
  const statusMeta = auditStatusMeta(audit.score?.overall_status);
  const actionFindings = audit.findings.filter((finding) => requiresAction(finding.status));
  const breakdown = severityBreakdown(audit.findings);

  return (
    <div>
      <h1 className="page-title">
        <span className="mono">{audit.audit_id}</span>
      </h1>
      <p className="page-subtitle">
        <Link className="link" to="/audits">
          ← 返回审计列表
        </Link>{" "}
        · 项目 <span className="mono">{audit.project_id}</span>
      </p>

      <div className="grid">
        <div className="stat-card">
          <p className="stat-value">
            <Badge label={statusMeta.label} tone={statusMeta.tone} />
          </p>
          <p className="stat-label">审计状态</p>
        </div>
        <div className="stat-card">
          <p className="stat-value">{audit.findings.length}</p>
          <p className="stat-label">发现项</p>
        </div>
        <div className="stat-card">
          <p className="stat-value">{actionFindings.length}</p>
          <p className="stat-label">需处理</p>
        </div>
        <div className="stat-card">
          <p className="stat-value">
            {audit.score ? Math.round(audit.score.overall_score * 100) : "—"}
          </p>
          <p className="stat-label">得分</p>
        </div>
      </div>

      {audit.score?.overall_status === "REVIEW_REQUIRED" && (
        <InfoBanner>
          <p>{REVIEW_REQUIRED_EXPLANATION}</p>
          <p className="mt-2">
            <Link className="btn btn-primary btn-sm" to={`/audits/${audit.audit_id}/review`}>
              查看并处理 Review
            </Link>
          </p>
        </InfoBanner>
      )}

      <Card title="审计概要">
        <dl className="kv">
          <dt>标准版本</dt>
          <dd>{audit.standard_release}</dd>
          <dt>开始时间</dt>
          <dd>{formatDate(audit.started_at)}</dd>
          <dt>完成时间</dt>
          <dd>{formatDate(audit.completed_at)}</dd>
          <dt>覆盖率</dt>
          <dd>{audit.score ? `${Math.round(audit.score.coverage * 100)}%` : "—"}</dd>
          <dt>MUST 通过/失败</dt>
          <dd>
            {audit.score ? `${audit.score.must_passed}/${audit.score.must_failed}` : "—"}
          </dd>
          <dt>待审查项</dt>
          <dd>{audit.pending_review ?? 0}</dd>
        </dl>
      </Card>

      {breakdown.length > 0 && (
        <Card title="严重程度分布">
          <div className="actions" style={{ margin: 0 }}>
            {breakdown.map(({ severity, count }) => (
              <Badge key={severity} label={`${severity} ${count}`} tone={severityTone(severity)} />
            ))}
          </div>
        </Card>
      )}

      <h2 className="section-title">发现项</h2>
      {audit.findings.length === 0 ? (
        <EmptyState title="没有发现项" icon="✓" />
      ) : (
        audit.findings.map((finding) => {
          const fMeta = findingStatusMeta(finding.status);
          return (
            <div className="finding" key={finding.finding_id}>
              <div className="finding-header">
                <Badge label={finding.severity} tone={severityTone(finding.severity)} />
                <Badge label={fMeta.label} tone={fMeta.tone} />
                <span className="finding-title">{finding.title}</span>
                <span className="finding-meta">
                  {finding.rule_id} {finding.file && `· ${finding.file}`}
                  {formatLineRange(finding.start_line, finding.end_line)}
                </span>
              </div>
              {finding.message && (
                <p className="finding-desc">{finding.message}</p>
              )}
              {finding.evidence.length > 0 && (
                <div className="finding-evidence">
                  {finding.evidence.map((evidence) =>
                    evidence.excerpt ? evidence.excerpt : evidence.normalized_value,
                  ).join("\n\n")}
                </div>
              )}
              {finding.remediation && (
                <p className="finding-recommendation">建议：{finding.remediation}</p>
              )}
            </div>
          );
        })
      )}
    </div>
  );
}
