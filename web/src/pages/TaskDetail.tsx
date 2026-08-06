import { useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { api, type CodeTask, type TaskRun } from "../api/client";
import { useApi, useToast } from "../lib/hooks";
import {
  Badge,
  Card,
  ErrorBanner,
  InfoBanner,
  Loading,
  ToastStack,
} from "../components/ui";
import { ExecutionTimeline } from "../components/ExecutionTimeline";
import {
  controlModeMeta,
  envSourceLabel,
  reviewResultMeta,
  runStatusMeta,
  taskStatusMeta,
} from "../lib/status";

const TERMINAL = new Set(["COMPLETED", "FAILED", "CANCELLED", "APPROVED", "REJECTED"]);

function RunView({ run, onReload }: { run: TaskRun; onReload: () => void }) {
  const { push: pushToast } = useToast();
  const [expanded, setExpanded] = useState(false);
  const [busy, setBusy] = useState("");
  const running = run.status === "RUNNING";
  const terminal = TERMINAL.has(run.status);
  const violation = run.policy_violation && Object.keys(run.policy_violation).length > 0;
  const runStatus = runStatusMeta(run.status);
  const controlMode = controlModeMeta(run.provider_control_mode);

  async function cancel() {
    setBusy("cancel");
    try {
      const reason = window.prompt("取消原因（可选）：", "用户取消") ?? "用户取消";
      await api.e3CancelRun(run.run_id, reason);
      onReload();
    } catch (err) {
      pushToast("err", err instanceof Error ? err.message : "取消失败");
    } finally {
      setBusy("");
    }
  }

  return (
    <Card className="mt-4" title={`第 ${run.payload?.round ?? "—"} 轮运行 ${run.run_id}${run.payload?.repair ? "（修复轮）" : ""}`}>
      <dl className="kv">
        <dt>状态</dt>
        <dd>
          <Badge label={runStatus.label} tone={runStatus.tone} />
          {runStatus.next && <span className="hint"> {runStatus.next}</span>}
        </dd>
        {run.payload?.repair && (
          <>
            <dt>本轮修复依据</dt>
            <dd>
              {(run.payload.repair_evidence ?? []).length > 0 ? (
                <ul className="checks">
                  {(run.payload.repair_evidence ?? []).map((item, index) => (
                    <li key={index}>
                      <span className="check-name">
                        {item.criterion}：{item.passed ? "通过" : "未通过"}
                      </span>
                    </li>
                  ))}
                </ul>
              ) : (
                <span className="muted">—</span>
              )}
            </dd>
          </>
        )}
        <dt>执行器</dt>
        <dd>{run.host_type || "—"}</dd>
        <dt>模型来源</dt>
        <dd>
          {run.provider_control_mode ? (
            <>
              {controlMode.label} <span className="hint">{controlMode.desc}</span>
            </>
          ) : (
            "—"
          )}
        </dd>
        <dt>方案快照</dt>
        <dd>
          {run.profile_snapshot ? (
            <>
              <span className="mono">{String(run.profile_snapshot.profile_id || "")}</span> · v
              {String(run.profile_snapshot.version ?? "") || "—"} · 预算{" "}
              {String(run.profile_snapshot.max_model_requests ?? "") || "—"} 请求
              <span className="hint">（本运行启动时固化的配置，修改执行方案不影响此快照）</span>
            </>
          ) : (
            "—"
          )}
        </dd>
        <dt>最终生效模型</dt>
        <dd>
          {run.requested_model || "—"} → {run.reported_model || "—"}
        </dd>
        <dt>模型请求</dt>
        <dd>{run.model_request_count}</dd>
        <dt>变更文件</dt>
        <dd className="mono">{(run.diff_summary?.changed_files ?? []).join(", ") || "—"}</dd>
      </dl>

      {running && (
        <>
          <InfoBanner>任务正在执行，事件实时更新中…</InfoBanner>
          <div className="actions" style={{ marginTop: "0.5rem" }}>
            <button className="btn btn-sm btn-ghost" onClick={() => void cancel()} disabled={busy === "cancel"}>
              {busy === "cancel" ? "取消中…" : "取消任务"}
            </button>
          </div>
        </>
      )}
      {terminal && run.status !== "COMPLETED" && (
        <div className="actions" style={{ marginTop: "0.5rem" }}>
          <span className="hint">执行未成功。可点击任务下方的「再次运行」重试。</span>
        </div>
      )}
      {violation && (
        <div className="error-banner">
          <p>
            <strong>策略违规：</strong>
            {String(run.policy_violation.type ?? run.policy_violation.action ?? "")}
            {run.policy_violation.path ? `（文件：${String(run.policy_violation.path)}）` : ""}
          </p>
          <p className="muted" style={{ marginTop: "0.25rem" }}>
            已终止 Host。可能原因：修改了允许范围之外的文件，或超出模型请求预算。
            请检查文件范围与执行配置中的预算，然后新建任务重试。
          </p>
        </div>
      )}
      {run.status === "FAILED" && (
        <div className="error-banner">
          <p>
            <strong>任务执行失败。</strong>
          </p>
          <p className="muted" style={{ marginTop: "0.25rem" }}>
            {typeof run.payload?.error === "string"
              ? String(run.payload.error)
              : "Host 未能完成执行。请确认 Agent Host 已安装、Provider 配置有效且可访问，然后重试。"}
            可尝试：检查 /hosts 与 /providers 的连接测试，或更换执行配置。
          </p>
        </div>
      )}

      <h3 className="section-title">执行时间线</h3>
      <ExecutionTimeline events={run.events} running={running} />

      {run.test_results.length > 0 && (
        <>
          <h3 className="section-title">测试（AES 独立执行）</h3>
          {run.test_results.map((test, index) => (
            <div key={index} className="finding">
              <p>
                <Badge
                  label={test.exit_code === 0 ? `通过 ${test.passed}` : `失败 exit ${test.exit_code}`}
                  tone={test.exit_code === 0 ? "ok" : "err"}
                />{" "}
                {test.command}
                {test.kind === "evidence" && <Badge label="证据命令" tone="info" />}
              </p>
              <dl className="kv">
                <dt>解析后命令</dt>
                <dd className="mono">{test.resolved_command || test.command}</dd>
                <dt>Python 路径</dt>
                <dd className="mono">{test.python_path || "—"}</dd>
                <dt>解释器来源</dt>
                <dd>{envSourceLabel(test.env_source)}</dd>
                {test.working_directory && (
                  <>
                    <dt>工作目录</dt>
                    <dd className="mono">{test.working_directory}</dd>
                  </>
                )}
              </dl>
              <button className="btn btn-sm btn-ghost" onClick={() => setExpanded(!expanded)}>
                {expanded ? "收起测试输出" : "查看测试输出"}
              </button>
              {expanded && (
                <pre className="finding-evidence" style={{ marginTop: "0.5rem" }}>
                  {test.stdout}
                  {test.stderr}
                </pre>
              )}
            </div>
          ))}
        </>
      )}

      {run.review && (
        <>
          <h3 className="section-title">独立证据审查</h3>
          <p>
            结论：{" "}
            <Badge
              label={reviewResultMeta(run.review.status).label}
              tone={reviewResultMeta(run.review.status).tone}
            />
          </p>
          <p className="hint">
            审查者：aes-reviewer（独立于执行 Agent，基于 Diff / 测试退出码 / 文件证据）
          </p>
          {run.review.checks.length === 0 && <p className="muted">暂无逐项证据</p>}
          <ul className="checks">
            {run.review.checks.map((check, index) => (
              <li key={index}>
                <span className="check-name">
                  {check.criterion ?? check.name}：{check.passed ? "通过" : "未通过"}
                </span>{" "}
                {check.evidence ? `· ${check.evidence}` : check.detail ? `· ${check.detail}` : ""}
              </li>
            ))}
          </ul>
        </>
      )}

      {run.diff && (
        <>
          <h3 className="section-title">Diff</h3>
          <button className="btn btn-sm btn-ghost" onClick={() => setExpanded(!expanded)}>
            {expanded ? "收起 Diff" : "查看 Diff"}
          </button>
          {expanded && <pre className="finding-evidence" style={{ maxHeight: 320 }}>{run.diff}</pre>}
        </>
      )}
    </Card>
  );
}

export function TaskDetail() {
  const { taskId = "" } = useParams();
  const navigate = useNavigate();
  const { data, loading, error, reload } = useApi(() => api.e3GetTask(taskId), [taskId]);
  const xps = useApi(() => api.e3ExecutionProfiles(), []);
  const { items, push, remove } = useToast();
  const [busy, setBusy] = useState("");
  const [xpId, setXpId] = useState("");
  const [runs, setRuns] = useState<Record<string, TaskRun>>({});

  const task: CodeTask | null = data?.task ?? null;

  // Load full run data once, then poll any still-running runs every 2s.
  useEffect(() => {
    if (!task) return;
    let cancelled = false;
    void Promise.all(task.runs.map((r) => api.e3GetRun(r.run_id))).then((results) => {
      if (cancelled) return;
      setRuns((prev) => {
        const next = { ...prev };
        for (const { run } of results) next[run.run_id] = run;
        return next;
      });
    });
    const interval = window.setInterval(() => {
      const running = task.runs.filter((r) => r.status === "RUNNING");
      if (running.length === 0) return;
      void Promise.all(running.map((r) => api.e3GetRun(r.run_id))).then((results) => {
        setRuns((prev) => {
          const next = { ...prev };
          for (const { run } of results) next[run.run_id] = run;
          return next;
        });
      });
    }, 2000);
    return () => {
      cancelled = true;
      window.clearInterval(interval);
    };
  }, [task]);

  async function generatePlan() {
    setBusy("plan");
    try {
      await api.e3GeneratePlan(taskId, xpId);
      push("ok", "计划已生成");
      reload();
    } catch (err) {
      push("err", err instanceof Error ? err.message : "生成计划失败");
    } finally {
      setBusy("");
    }
  }

  async function approvePlan() {
    if (!task?.plan) return;
    setBusy("approve");
    try {
      await api.e3ApprovePlan(taskId, task.plan.plan_id);
      push("ok", "计划已批准");
      reload();
    } catch (err) {
      push("err", err instanceof Error ? err.message : "批准失败");
    } finally {
      setBusy("");
    }
  }

  async function startRun() {
    setBusy("run");
    try {
      await api.e3StartRun(taskId, xpId);
      push("ok", "任务已启动");
      reload();
    } catch (err) {
      push("err", err instanceof Error ? err.message : "启动失败");
    } finally {
      setBusy("");
    }
  }

  async function decide(runId: string, decision: "APPROVED" | "REJECTED") {
    setBusy(`decide-${runId}`);
    try {
      await api.e3Decide(runId, decision, decision === "APPROVED" ? "已批准" : "已拒绝");
      push("ok", decision === "APPROVED" ? "已批准结果" : "已拒绝结果");
      reload();
    } catch (err) {
      push("err", err instanceof Error ? err.message : "操作失败");
    } finally {
      setBusy("");
    }
  }

  if (loading && !task) return <Loading />;
  if (error) return <ErrorBanner message={error} />;
  if (!task) return <ErrorBanner message="任务不存在" />;

  const plan = task.plan;
  const taskStatus = taskStatusMeta(task.status);

  return (
    <div>
      <h1 className="page-title">
        {task.title}{" "}
        <Badge label={taskStatus.label} tone={taskStatus.tone} />
      </h1>
      <p className="page-subtitle">
        <Link className="link" to="/tasks">
          ← 返回任务列表
        </Link>{" "}
        · 项目 <span className="mono">{task.project_id}</span>
        {taskStatus.next && <> · <span className="hint">{taskStatus.next}</span></>}
      </p>

      <Card title="目标">
        <p>{task.goal}</p>
        <dl className="kv">
          <dt>允许修改</dt>
          <dd className="mono">{task.files_allowed.join(", ")}</dd>
          <dt>禁止修改</dt>
          <dd className="mono">{task.files_forbidden.join(", ")}</dd>
          <dt>测试命令</dt>
          <dd className="mono">{task.test_command}</dd>
        </dl>
      </Card>

      {!plan && (
        <div className="field">
          <label htmlFor="task-xp">执行配置</label>
          <select id="task-xp" className="select" value={xpId} onChange={(e) => setXpId(e.target.value)}>
            <option value="">默认（Generic Command Host）</option>
            {xps.data?.profiles.map((xp) => (
              <option key={xp.profile_id} value={xp.profile_id}>
                {xp.name}（{xp.host_type}
                {xp.provider_type ? ` + ${xp.provider_type}` : ""}）
              </option>
            ))}
          </select>
        </div>
      )}

      {!plan ? (
        <div className="actions">
          <button className="btn btn-primary" onClick={() => void generatePlan()} disabled={busy === "plan"}>
            {busy === "plan" ? "生成中…" : "生成计划"}
          </button>
        </div>
      ) : (
        <Card title="执行计划">
          <dl className="kv">
            <dt>目标</dt>
            <dd>{plan.goal}</dd>
            <dt>风险</dt>
            <dd>{plan.risk_level}</dd>
            <dt>估算模型请求</dt>
            <dd>{plan.estimated_model_requests}</dd>
            <dt>回滚策略</dt>
            <dd>{plan.rollback_strategy}</dd>
            <dt>计划状态</dt>
            <dd>
              <Badge
                label={plan.status === "APPROVED" ? "已批准" : plan.status === "DRAFT" ? "草稿" : plan.status}
                tone={plan.status === "APPROVED" ? "ok" : "warn"}
              />
            </dd>
          </dl>
          <h3 className="section-title">步骤</h3>
          <ol>
            {plan.steps.map((step, index) => (
              <li key={index}>{step}</li>
            ))}
          </ol>
          <InfoBanner className="mt-2">
            {plan.status !== "APPROVED"
              ? "批准计划 = 确认文件范围、测试命令与预算。未经批准，AES 不会启动 Agent 或修改任何代码。"
              : "计划已批准。点击「启动任务」后才会按执行配置启动 Agent Host 修改代码。"}
          </InfoBanner>
          <div className="actions">
            {plan.status !== "APPROVED" ? (
              <button className="btn btn-primary" onClick={() => void approvePlan()} disabled={busy === "approve"}>
                {busy === "approve" ? "批准中…" : "批准计划"}
              </button>
            ) : (
              <button className="btn btn-primary" onClick={() => void startRun()} disabled={busy === "run"}>
                {busy === "run" ? "启动中…" : "启动任务"}
              </button>
            )}
          </div>
        </Card>
      )}

      {/* -------- 任务生命周期（S13 §3）：作废 / 归档 / 克隆为新任务 -------- */}
      <Card className="mt-4" title="任务生命周期">
        <div className="actions" style={{ margin: 0 }}>
          <button
            className="btn btn-sm btn-danger"
            disabled={busy === "void" || task.status === "VOIDED"}
            onClick={() => {
              const reason = window.prompt("作废原因（可选）：", "用户作废") ?? "用户作废";
              void api.e3VoidTask(taskId, reason).then(() => {
                push("ok", "任务已作废（释放关联 Finding）");
                reload();
              }).catch((err) => push("err", err instanceof Error ? err.message : "作废失败"));
            }}
          >
            {task.status === "VOIDED" ? "已作废" : "作废任务"}
          </button>
          <button
            className="btn btn-sm btn-ghost"
            disabled={busy === "archive" || task.status === "RUNNING"}
            onClick={() => {
              void api.e3ArchiveTask(taskId).then(() => {
                push("ok", "任务已归档");
                reload();
              }).catch((err) => push("err", err instanceof Error ? err.message : "归档失败"));
            }}
          >
            归档
          </button>
          <button
            className="btn btn-sm btn-secondary"
            disabled={busy === "clone"}
            onClick={() => {
              void api.e3CloneTask(taskId).then(({ task: clone }) => {
                push("ok", `已克隆为新任务：${clone.task_id}（保留原任务快照）`);
                navigate(`/tasks/${clone.task_id}`);
              }).catch((err) => push("err", err instanceof Error ? err.message : "克隆失败"));
            }}
          >
            克隆为新任务（修正配置后重试）
          </button>
          <span className="hint">
            作废后该任务进入终态，关联 Finding 可重新生成修复任务；克隆会创建新任务（Attempt+1）。
          </span>
        </div>
      </Card>

      <h2 className="section-title">运行记录</h2>
      {task.runs.length === 0 ? (
        <p className="muted">暂无运行。批准计划后即可启动任务。</p>
      ) : (
        task.runs.map((runSummary) => {
          const full = runs[runSummary.run_id];
          return full ? (
            <RunView key={runSummary.run_id} run={full} onReload={reload} />
          ) : (
            <Loading key={runSummary.run_id} text="加载运行记录…" />
          );
        })
      )}

      {task.runs.length > 0 && (
        <div className="actions mt-4">
          {task.runs.map((runSummary) => {
            const run = runs[runSummary.run_id];
            if (!run) return null;
            if (run.status === "COMPLETED" || run.status === "APPROVED" || run.status === "REJECTED") {
              return (
                <div key={runSummary.run_id} className="actions" style={{ margin: 0 }}>
                  {run.status !== "APPROVED" && run.status !== "REJECTED" && (
                    <>
                      <button className="btn btn-secondary" onClick={() => void decide(run.run_id, "APPROVED")} disabled={busy === `decide-${run.run_id}`}>
                        批准结果
                      </button>
                      <button className="btn btn-ghost" onClick={() => void decide(run.run_id, "REJECTED")} disabled={busy === `decide-${run.run_id}`}>
                        拒绝结果
                      </button>
                    </>
                  )}
                  <button
                    className="btn btn-secondary"
                    onClick={() => {
                      void api.e3Report(run.run_id, "markdown").then(({ report }) => {
                        push("ok", "报告已生成（控制台）");
                        console.log(report);
                      });
                    }}
                  >
                    查看报告
                  </button>
                  <button
                    className="btn btn-ghost"
                    onClick={() => void startRun()}
                    disabled={busy === "run"}
                  >
                    {busy === "run" ? "启动中…" : "再次运行"}
                  </button>
                </div>
              );
            }
            return null;
          })}
        </div>
      )}

      <ToastStack items={items} onRemove={remove} />
    </div>
  );
}
