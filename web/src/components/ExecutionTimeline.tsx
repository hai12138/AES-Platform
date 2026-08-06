import { useState } from "react";
import type { TaskEvent } from "../api/client";
import { Badge } from "./ui";
import { eventSourceMeta } from "../lib/status";

/* S13 §6 — structured realtime execution timeline.
   Phases map to a 1/6..6/6 progress; each event shows time/source/phase/status/
   message/duration and an expandable redacted detail (file/command/model request
   + budget usage). Long silence while running triggers stall detection. */

const PHASE_ORDER = ["preflight", "prepare", "instruct", "implement", "test", "review", "wait"];

const PHASE_LABEL: Record<string, string> = {
  preflight: "启动前检查",
  prepare: "准备工作区",
  instruct: "生成并下发 Agent 指令",
  implement: "实现（Coding Agent）",
  test: "运行测试",
  review: "独立审查",
  wait: "等待用户处理",
};

const PHASE_PROGRESS: Record<string, string> = {
  preflight: "1/6 · 启动前检查",
  prepare: "2/6 · 准备工作区",
  instruct: "3/6 · 下发指令",
  implement: "3/6 · 实现中",
  test: "4/6 · 测试",
  review: "5/6 · 审查",
  wait: "6/6 · 等待批准",
};

function redact(text: string): string {
  // Never render model hidden reasoning, Secrets, Authorization headers or
  // full API keys.
  return text
    .replace(/(Authorization|authorization):\s*\S+/g, "$1: ***")
    .replace(/(sk-[A-Za-z0-9]{6})[A-Za-z0-9]+/g, "$1***")
    .replace(/(Bearer\s+)[A-Za-z0-9._-]+/g, "$1***")
    .replace(/(api[_-]?key[=: ]+)\S+/gi, "$1***")
    .replace(/(secret[=: ]+)\S+/gi, "$1***");
}

function formatTime(iso: string | null | undefined): string {
  if (!iso) return "—";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return "—";
  return d.toLocaleTimeString("zh-CN", { hour12: false });
}

function durationMs(a: string | null | undefined, b: string | null | undefined): string {
  if (!a || !b) return "";
  const da = new Date(a).getTime();
  const db = new Date(b).getTime();
  if (Number.isNaN(da) || Number.isNaN(db) || da <= 0) return "";
  return `${Math.max(0, db - da)}ms`;
}

function eventPhaseLabel(phase: string): string {
  return PHASE_LABEL[phase] ?? "—";
}

export function ExecutionTimeline({
  events,
  running,
  stallThresholdMs = 30000,
}: {
  events: TaskEvent[];
  running: boolean;
  stallThresholdMs?: number;
}) {
  const [open, setOpen] = useState<number | null>(null);
  const currentPhase = [...events].reverse().find((e) => e.phase)?.phase ?? "";
  const phaseIndex = PHASE_ORDER.indexOf(currentPhase);

  // Stall detection: a RUNNING run with no new events for a while.
  let stalled = false;
  if (running && events.length > 0) {
    const last = events[events.length - 1];
    const lastMs = new Date(last.timestamp).getTime();
    if (!Number.isNaN(lastMs) && Date.now() - lastMs > stallThresholdMs) stalled = true;
  }

  return (
    <div className="timeline">
      {/* phase progress */}
      <div className="timeline-progress">
        <div className="progress-track">
          {PHASE_ORDER.map((phase) => {
            const idx = PHASE_ORDER.indexOf(phase);
            const done = phaseIndex >= idx;
            const active = phaseIndex === idx;
            return (
              <span
                key={phase}
                className={`progress-seg ${done ? "done" : ""} ${active ? "active" : ""}`}
                title={PHASE_LABEL[phase]}
              />
            );
          })}
        </div>
        <span className="hint">
          {currentPhase ? (PHASE_PROGRESS[currentPhase] ?? PHASE_LABEL[currentPhase]) : "尚未进入阶段"}
        </span>
      </div>

      {stalled && (
        <div className="error-banner" style={{ marginTop: "0.5rem" }}>
          <p>
            <strong>检测到执行长时间无事件，已超过 {(stallThresholdMs / 1000).toFixed(0)} 秒。</strong>
          </p>
          <p className="muted" style={{ marginTop: "0.25rem" }}>
            可能正在等待模型响应或子进程卡住。可用操作：取消任务（会终止子进程树）、或在下方查看最近事件。
          </p>
        </div>
      )}

      {events.length === 0 ? (
        <p className="muted">暂无事件</p>
      ) : (
        <ul className="timeline-list">
          {events.slice(-60).map((event, index) => {
            const sourceMeta = eventSourceMeta(event.source);
            const prev = index > 0 ? events[Math.max(0, events.length - 60) + index - 1] : null;
            const meta = event.metadata ?? {};
            const detailBits: string[] = [];
            if (event.phase) detailBits.push(`阶段：${eventPhaseLabel(event.phase)}`);
            if (meta.model_request_index != null) detailBits.push(`模型请求 #${meta.model_request_index}`);
            if (meta.budget_used != null) detailBits.push(`预算占用 ${meta.budget_used}`);
            if (meta.file) detailBits.push(`文件：${redact(String(meta.file))}`);
            if (meta.command) detailBits.push(`命令：${redact(String(meta.command))}`);
            const expandable = open === event.sequence;
            return (
              <li key={event.sequence} className={`timeline-event ${event.status === "error" ? "is-error" : ""}`}>
                <div className="timeline-head">
                  <Badge label={sourceMeta.label} tone={sourceMeta.tone} />
                  <span className="timeline-time">{formatTime(event.timestamp)}</span>
                  <span className="timeline-phase">{eventPhaseLabel(event.phase)}</span>
                  <span className="timeline-message">{redact(event.message)}</span>
                </div>
                <div className="timeline-meta">
                  {event.status && <span className="hint">状态：{event.status}</span>}
                  {durationMs(prev?.timestamp, event.timestamp) && (
                    <span className="hint">耗时：{durationMs(prev?.timestamp, event.timestamp)}</span>
                  )}
                  {detailBits.length > 0 && (
                    <button className="btn btn-sm btn-ghost" onClick={() => setOpen(expandable ? null : event.sequence)}>
                      {expandable ? "收起详情" : "展开详情"}
                    </button>
                  )}
                </div>
                {expandable && detailBits.length > 0 && (
                  <pre className="finding-evidence" style={{ marginTop: "0.25rem" }}>
                    {detailBits.join("\n")}
                  </pre>
                )}
              </li>
            );
          })}
        </ul>
      )}
    </div>
  );
}
