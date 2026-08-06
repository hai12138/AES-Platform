import { useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { api, type FixTaskDraft, type ReviewFinding, type ReviewGuidance } from "../api/client";
import { useApi, useToast } from "../lib/hooks";
import { auditStatusMeta, REVIEW_REQUIRED_EXPLANATION, severityTone } from "../lib/status";
import {
  Badge,
  Card,
  Dialog,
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

  // Bulk operations (S13 §6).
  const [severity, setSeverity] = useState("");
  const [category, setCategory] = useState("");
  const [bulkConfirm, setBulkConfirm] = useState<{
    decision: "APPROVED" | "REJECTED";
    findingIds: string[];
    label: string;
  } | null>(null);
  const [bulkBusy, setBulkBusy] = useState(false);

  // Fix-task draft (preview before create, idempotent).
  const [draft, setDraft] = useState<FixTaskDraft | null>(null);
  const [draftBusy, setDraftBusy] = useState(false);

  async function act(finding: ReviewFinding, decision: "APPROVED" | "REJECTED") {
    setPending(finding.finding_id);
    try {
      await api.applyReview(auditId, finding.finding_id, decision);
      push("ok", decision === "APPROVED" ? "已批准该发现项" : "已拒绝该发现项（记录原因，不执行）");
      reload();
    } catch (err) {
      push("err", err instanceof Error ? err.message : "操作失败");
    } finally {
      setPending(null);
    }
  }

  const review = data?.review ?? null;
  const actionable = (review?.findings ?? []).filter((finding) => finding.requires_action);
  const filtered = actionable.filter(
    (f) => (!severity || f.severity === severity) && (!category || f.category === category),
  );

  async function runBulk() {
    if (!bulkConfirm) return;
    setBulkBusy(true);
    try {
      await api.applyReviewBatch(auditId, bulkConfirm.decision, {
        finding_ids: bulkConfirm.findingIds,
      });
      push(
        "ok",
        bulkConfirm.decision === "APPROVED"
          ? `已批量批准 ${bulkConfirm.findingIds.length} 个发现项`
          : `已批量拒绝 ${bulkConfirm.findingIds.length} 个发现项（记录原因，不执行）`,
      );
      setBulkConfirm(null);
      reload();
    } catch (err) {
      push("err", err instanceof Error ? err.message : "批量操作失败");
    } finally {
      setBulkBusy(false);
    }
  }

  async function openDraft(findingIds: string[]) {
    setDraftBusy(true);
    try {
      const result = await api.fixTaskDraft(auditId, findingIds);
      setDraft(result);
    } catch (err) {
      push("err", err instanceof Error ? err.message : "生成任务草案失败");
    } finally {
      setDraftBusy(false);
    }
  }

  async function confirmDraft() {
    if (!draft) return;
    setDraftBusy(true);
    try {
      const result = await api.createFixTask(auditId, draft.finding_ids, {
        execution_profile_id: draft.execution_profile_id || undefined,
        priority: draft.priority,
        max_rounds: draft.max_rounds,
        test_command: draft.test_command,
      });
      push("ok", "已创建修复任务（尚未执行）");
      setDraft(null);
      reload();
      navigate(`/tasks/${result.task.task_id}`);
    } catch (err) {
      push("err", err instanceof Error ? err.message : "创建修复任务失败");
    } finally {
      setDraftBusy(false);
    }
  }

  if (loading && !data) return <Loading />;
  if (error) return <ErrorBanner message={error} />;
  if (!data || !review) return <ErrorBanner message="审查不存在" />;

  const statusMeta = auditStatusMeta(review.status);
  const approved = actionable.filter((finding) => finding.decision === "APPROVED");
  const categories = Array.from(new Set(actionable.map((f) => f.category))).sort();
  const severities = Array.from(new Set(actionable.map((f) => f.severity))).sort();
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

      {/* -------- 批量操作工具栏 -------- */}
      {actionable.length > 0 && (
        <Card className="mb-4" title="批量操作（二次确认后生效，只记录决策，不改代码）">
          <div className="filter-bar">
            <select className="select" value={severity} onChange={(e) => setSeverity(e.target.value)}>
              <option value="">全部严重级别</option>
              {severities.map((s) => (
                <option key={s} value={s}>
                  {s}
                </option>
              ))}
            </select>
            <select className="select" value={category} onChange={(e) => setCategory(e.target.value)}>
              <option value="">全部类别</option>
              {categories.map((c) => (
                <option key={c} value={c}>
                  {c}
                </option>
              ))}
            </select>
            <span className="muted">
              当前筛选命中 {filtered.length} 项
              {(severity || category) && `（共 ${actionable.length} 项待处理）`}
            </span>
          </div>
          <div className="actions" style={{ margin: "0" }}>
            <button
              className="btn btn-sm btn-secondary"
              disabled={filtered.length === 0}
              onClick={() =>
                setBulkConfirm({
                  decision: "APPROVED",
                  findingIds: filtered.map((f) => f.finding_id),
                  label: `批准当前筛选的 ${filtered.length} 个发现项`,
                })
              }
            >
              全部批准
            </button>
            <button
              className="btn btn-sm btn-secondary"
              disabled={filtered.length === 0}
              onClick={() =>
                setBulkConfirm({
                  decision: "REJECTED",
                  findingIds: filtered.map((f) => f.finding_id),
                  label: `拒绝当前筛选的 ${filtered.length} 个发现项`,
                })
              }
            >
              全部拒绝
            </button>
            <button
              className="btn btn-sm btn-secondary"
              disabled={filtered.length === 0}
              onClick={() =>
                setBulkConfirm({
                  decision: "APPROVED",
                  findingIds: filtered.map((f) => f.finding_id),
                  label: `按筛选结果批量批准（${filtered.length} 项）`,
                })
              }
            >
              按筛选结果批量批准
            </button>
            {approved.length > 0 && (
              <button
                className="btn btn-sm btn-primary"
                disabled={draftBusy}
                onClick={() => void openDraft(approved.map((f) => f.finding_id))}
              >
                {draftBusy ? "生成草案中…" : "从已批准问题创建修复任务"}
              </button>
            )}
          </div>
        </Card>
      )}

      {allDecided && (
        <Card title="下一步" className="mt-4">
          <p className="muted">所有需要处理的发现项均已完成决策。</p>
          {approved.length > 0 ? (
            <p className="muted">
              已批准 {approved.length} 个发现项。你可以把它们汇总为一个修复任务草案：
              先预览并调整，再批准创建（不会直接启动 Agent）。
            </p>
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
        filtered.map((finding) => (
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
              {finding.task_id && (
                <Link className="link" to={`/tasks/${finding.task_id}`}>
                  <Badge label={`已关联任务 ${finding.task_id}`} tone="info" />
                </Link>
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
            {(finding.attempts?.length ?? 0) > 0 && (
              <p className="muted">
                修复尝试历史：{" "}
                {finding.attempts!.map((attempt) => (
                  <Link key={attempt.task_id} className="link" to={`/tasks/${attempt.task_id}`}>
                    Attempt {attempt.attempt_no}
                  </Link>
                )).reduce<React.ReactNode[]>((acc, node, i) => {
                  if (i > 0) acc.push(" · ");
                  acc.push(node);
                  return acc;
                }, [])}
              </p>
            )}
            {finding.task_id && (
              <div className="actions" style={{ margin: "0.25rem 0 0" }}>
                <Link className="btn btn-sm btn-ghost" to={`/tasks/${finding.task_id}`}>
                  查看关联任务 {finding.task_id}
                </Link>
                <button
                  className="btn btn-sm btn-danger"
                  onClick={() => {
                    void api.e3VoidTask(finding.task_id!, "审查页作废失败任务").then(() => {
                      push("ok", "关联失败任务已作废（Finding 已释放，可重新生成修复任务）");
                      reload();
                    }).catch((err) => push("err", err instanceof Error ? err.message : "作废失败"));
                  }}
                >
                  作废失败任务（释放 Finding）
                </button>
              </div>
            )}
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

      {/* -------- 批量操作二次确认 -------- */}
      {bulkConfirm && (
        <Dialog
          title={bulkConfirm.label}
          danger={bulkConfirm.decision === "REJECTED"}
          onCancel={() => setBulkConfirm(null)}
          onConfirm={() => void runBulk()}
          confirmLabel={bulkBusy ? "处理中…" : bulkConfirm.decision === "APPROVED" ? "确认批准" : "确认拒绝"}
          busy={bulkBusy}
        >
          <p>
            将影响 {bulkConfirm.findingIds.length} 个发现项。该操作只记录你的决策，
            不会修改任何代码，也不会自动启动 Agent。
          </p>
          <p className="muted">已被拒/已批准的发现项不会重复写入；随时可在审查页重新决策。</p>
        </Dialog>
      )}

      {/* -------- 修复任务草案预览 -------- */}
      {draft && (
        <Dialog
          title="修复任务草案（预览与调整后再创建）"
          onCancel={() => setDraft(null)}
          onConfirm={() => void confirmDraft()}
          confirmLabel={draftBusy ? "创建中…" : "批准创建"}
          busy={draftBusy}
        >
          <p className="muted">
            草案尚未创建任何任务；批准后才会创建任务（仍需生成计划→批准→才执行）。
          </p>
          {draft.already_linked.length > 0 && (
            <p className="error-banner">
              {draft.already_linked.length} 个发现项已关联其他任务，不会重复生成。
            </p>
          )}
          <div className="field">
            <label>任务目标</label>
            <textarea className="textarea" rows={4} value={draft.goal} readOnly />
          </div>
          <div className="field">
            <label>建议修改文件范围</label>
            <p className="mono">{draft.files_allowed.join("、") || "—"}</p>
          </div>
          <div className="field">
            <label>验收标准</label>
            <ul className="checks" style={{ margin: 0 }}>
              {draft.acceptance_criteria.map((c) => (
                <li key={c}>{c}</li>
              ))}
            </ul>
          </div>
          <div className="field">
            <label>测试命令</label>
            <p className="mono">{draft.test_command}</p>
          </div>
          <div className="field">
            <label>优先级 / 执行方案 / 轮次 / 预算</label>
            <p className="muted">
              {draft.priority} · {draft.execution_profile_name || "未指定执行方案（默认）"} ·{" "}
              最多 {draft.max_rounds} 轮 · {draft.budget.max_model_requests} 请求（
              {draft.budget.allow_paid_overage ? "允许超额" : "禁止超额"}）
            </p>
          </div>
          <div className="field">
            <label>Findings 引用（{draft.findings.length} 项）</label>
            <ul className="checks" style={{ margin: 0 }}>
              {draft.findings.map((f) => (
                <li key={f.finding_id}>
                  <span className="mono">{f.rule_id}</span> · {f.title}{" "}
                  {f.file_path ? `（${f.file_path}）` : ""}
                </li>
              ))}
            </ul>
          </div>
        </Dialog>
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
