import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api, type ReviewFinding } from "../api/client";
import { useApi, useToast } from "../lib/hooks";
import {
  auditStatusMeta,
  REVIEW_REQUIRED_EXPLANATION,
  severityTone,
} from "../lib/status";
import {
  Badge,
  Card,
  EmptyState,
  ErrorBanner,
  InfoBanner,
  Loading,
  ToastStack,
} from "../components/ui";

export function Review() {
  const { auditId = "" } = useParams();
  const { data, loading, error, reload } = useApi(() => api.getReview(auditId), [auditId]);
  const { items, push, remove } = useToast();
  const [pending, setPending] = useState<string | null>(null);

  async function act(finding: ReviewFinding, decision: "APPROVED" | "REJECTED") {
    setPending(finding.finding_id);
    try {
      const result = await api.applyReview(auditId, finding.finding_id, decision);
      push("ok", decision === "APPROVED" ? "已批准" : "已拒绝");
      reload();
      void result;
    } catch (err) {
      push("err", err instanceof Error ? err.message : "操作失败");
    } finally {
      setPending(null);
    }
  }

  if (loading && !data) return <Loading />;
  if (error) return <ErrorBanner message={error} />;
  if (!data) return <ErrorBanner message="审查不存在" />;

  const review = data.review;
  const statusMeta = auditStatusMeta(review.status);
  const actionable = review.findings.filter((finding) => finding.requires_action);

  return (
    <div>
      <h1 className="page-title">审查</h1>
      <p className="page-subtitle">
        <Link className="link" to={`/audits/${auditId}`}>
          ← 返回审计
        </Link>{" "}
        · 审计 <span className="mono">{auditId}</span> · 状态{" "}
        <Badge label={statusMeta.label} tone={statusMeta.tone} />
      </p>

      <div className="grid">
        <div className="stat-card">
          <p className="stat-value">{review.total_requires_action}</p>
          <p className="stat-label">需处理</p>
        </div>
        <div className="stat-card">
          <p className="stat-value">{review.reviewed_count}</p>
          <p className="stat-label">已处理</p>
        </div>
        <div className="stat-card">
          <p className="stat-value">{review.pending_review}</p>
          <p className="stat-label">待处理</p>
        </div>
      </div>

      {review.pending_review > 0 && (
        <InfoBanner>{REVIEW_REQUIRED_EXPLANATION}</InfoBanner>
      )}
      {review.pending_review === 0 && review.total_requires_action > 0 && (
        <InfoBanner>所有需要处理的发现项均已完成决策。</InfoBanner>
      )}

      {actionable.length === 0 ? (
        <EmptyState title="没有需要处理的发现项" icon="✓">
          <p className="muted">
            <Link className="link" to={`/audits/${auditId}`}>
              返回审计详情
            </Link>
          </p>
        </EmptyState>
      ) : (
        actionable.map((finding) => (
          <div className="finding" key={finding.finding_id}>
            <div className="finding-header">
              <Badge label={finding.severity} tone={severityTone(finding.severity)} />
              <span className="finding-title">{finding.title}</span>
              <span className="finding-meta">
                {finding.category} {finding.file_path && `· ${finding.file_path}`}
                {finding.line_or_location && ` ${finding.line_or_location}`}
              </span>
              {finding.decision && (
                <Badge
                  label={finding.decision === "APPROVED" ? "已批准" : "已拒绝"}
                  tone={finding.decision === "APPROVED" ? "ok" : "err"}
                />
              )}
            </div>
            {finding.description && (
              <p className="finding-desc">{finding.description}</p>
            )}
            {finding.evidence.length > 0 && (
              <div className="finding-evidence">
                {finding.evidence.map((evidence) =>
                  evidence.excerpt ? evidence.excerpt : evidence.normalized_value,
                ).join("\n\n")}
              </div>
            )}
            {finding.recommendation && (
              <p className="finding-recommendation">建议：{finding.recommendation}</p>
            )}
            {finding.note && <p className="muted">备注：{finding.note}</p>}
            <div className="finding-actions">
              <button
                className="btn btn-sm btn-secondary"
                disabled={pending !== null}
                onClick={() => void act(finding, "APPROVED")}
              >
                {pending === finding.finding_id ? "提交中…" : "批准"}
              </button>
              <button
                className="btn btn-sm btn-ghost"
                disabled={pending !== null}
                onClick={() => void act(finding, "REJECTED")}
              >
                {pending === finding.finding_id ? "提交中…" : "拒绝"}
              </button>
            </div>
          </div>
        ))
      )}

      <Card title="暂不处理" className="mt-4">
        <p className="muted">
          你可以随时返回。未作决策的发现项会保留在待处理列表，不会丢失或伪造状态。
        </p>
      </Card>
      <ToastStack items={items} onRemove={remove} />
    </div>
  );
}
