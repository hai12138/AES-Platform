import { useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { api, type ReviewFinding, type ReviewGuidance } from "../api/client";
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

function GuidancePanel({ guidance }: { guidance: ReviewGuidance }) {
  const [tab, setTab] = useState<"approve" | "reject">("approve");
  const current = guidance[tab];
  return (
    <Card title="批准 / 拒绝意味着什么？">
      <div className="actions" style={{ margin: "0.25rem 0 0.75rem" }}>
        <button
          className={`btn btn-sm ${tab === "approve" ? "btn-primary" : "btn-ghost"}`}
          onClick={() => setTab("approve")}
        >
          批准会发生什么
        </button>
        <button
          className={`btn btn-sm ${tab === "reject" ? "btn-primary" : "btn-ghost"}`}
          onClick={() => setTab("reject")}
        >
          拒绝会发生什么
        </button>
      </div>
      <ul className="checks">
        {current.what_happens.map((line) => (
          <li key={line}>
            <span className="check-name">{line}</span>
          </li>
        ))}
      </ul>
      <p className="hint" style={{ marginTop: "0.5rem" }}>
        下一步：{current.next_steps.join(" ")}
      </p>
      <p className="hint">如何撤销：{current.undo}</p>
      <InfoBanner className="mt-2">{guidance.never_automatic}</InfoBanner>
    </Card>
  );
}

export function Review() {
  const { auditId = "" } = useParams();
  const navigate = useNavigate();
  const { data, loading, error, reload } = useApi(() => api.getReview(auditId), [auditId]);
  const guidanceApi = useApi<{ guidance: ReviewGuidance }>(() => api.reviewGuidance(auditId), [auditId]);
  const { items, push, remove } = useToast();
  const [pending, setPending] = useState<string | null>(null);
  const [fixBusy, setFixBusy] = useState(false);

  async function act(finding: ReviewFinding, decision: "APPROVED" | "REJECTED") {
    setPending(finding.finding_id);
    try {
      const result = await api.applyReview(auditId, finding.finding_id, decision);
      push("ok", decision === "APPROVED" ? "已批准该发现项" : "已拒绝该发现项（记录原因，不执行）");
      reload();
      void result;
    } catch (err) {
      push("err", err instanceof Error ? err.message : "操作失败");
    } finally {
      setPending(null);
    }
  }

  async function createFixTask() {
    if (!review) return;
    const approved = review.findings.filter((f) => f.requires_action && f.decision === "APPROVED");
    setFixBusy(true);
    try {
      const result = await api.createFixTask(auditId, approved.map((f) => f.finding_id));
      push("ok", "已创建修复任务（尚未执行）");
      navigate(`/tasks/${result.task.task_id}`);
    } catch (err) {
      push("err", err instanceof Error ? err.message : "创建修复任务失败");
    } finally {
      setFixBusy(false);
    }
  }

  if (loading && !data) return <Loading />;
  if (error) return <ErrorBanner message={error} />;
  if (!data) return <ErrorBanner message="审查不存在" />;

  const review = data.review;
  const statusMeta = auditStatusMeta(review.status);
  const actionable = review.findings.filter((finding) => finding.requires_action);
  const approved = actionable.filter((finding) => finding.decision === "APPROVED");
  const allDecided = review.pending_review === 0 && review.total_requires_action > 0;
  const guidance = guidanceApi.data?.guidance ?? null;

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

      {guidance && <GuidancePanel guidance={guidance} />}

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
      {allDecided && (
        <Card title="下一步" className="mt-4">
          <p className="muted">所有需要处理的发现项均已完成决策。</p>
          {approved.length > 0 ? (
            <>
              <p className="muted">
                已批准 {approved.length} 个发现项。你可以把它们汇总为一个修复任务：
                AES 会生成计划，经你批准后才由 Agent Host 修改代码。
              </p>
              <div className="actions" style={{ marginTop: "0.75rem" }}>
                <button className="btn btn-primary" onClick={() => void createFixTask()} disabled={fixBusy}>
                  {fixBusy ? "创建中…" : "创建修复任务（计划→批准→执行）"}
                </button>
                <Link className="btn btn-secondary" to="/tasks">
                  进入 Agent 执行
                </Link>
              </div>
            </>
          ) : (
            <p className="muted">未批准任何发现项，无需修复任务。证据与记录均保留。</p>
          )}
        </Card>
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

      <Card title="说明" className="mt-4">
        <p className="muted">
          AES 只记录你的决策，不会自动修改代码、不会自动启动 Agent。
          所有代码变更都发生在任务流程中（计划 → 批准 → 执行）。
          未作决策的发现项会保留在待处理列表，不会丢失或伪造状态。
        </p>
      </Card>
      <ToastStack items={items} onRemove={remove} />
    </div>
  );
}
