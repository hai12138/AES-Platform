import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api/client";

interface DiagnosticsView {
  runtime: Record<string, unknown> | null;
  health: { overall?: string; checks?: Array<Record<string, string>> } | null;
  mode: string | null;
  dirs: Record<string, string> | null;
  error: string;
}

export function Diagnostics() {
  const [state, setState] = useState<DiagnosticsView>({
    runtime: null,
    health: null,
    mode: null,
    dirs: null,
    error: "",
  });

  useEffect(() => {
    let cancelled = false;
    api
      .diagnostics()
      .then((data) => {
        if (cancelled) return;
        const health = (data.health ?? null) as DiagnosticsView["health"];
        setState({
          runtime: (data.runtime ?? null) as Record<string, unknown> | null,
          health,
          mode: (data.mode as string) ?? null,
          dirs: (data.dirs ?? null) as Record<string, string> | null,
          error: "",
        });
      })
      .catch(() => {
        if (cancelled) return;
        setState((prev) => ({
          ...prev,
          error: "无法读取诊断信息，请确认本地后端正在运行。",
        }));
      });
    return () => {
      cancelled = true;
    };
  }, []);

  const runtimeStatus =
    typeof state.runtime?.status === "string" ? (state.runtime.status as string) : "—";

  return (
    <article className="doc">
      <h1>诊断信息</h1>

      {state.error && <div className="error-banner">{state.error}</div>}

      <h2>运行状态</h2>
      <dl className="kv">
        <dt>状态</dt>
        <dd>{runtimeStatus}</dd>
        <dt>运行模式</dt>
        <dd>{state.mode ?? "—"}</dd>
      </dl>

      <h2>目录</h2>
      {state.dirs ? (
        <dl className="kv">
          {Object.entries(state.dirs).map(([key, value]) => (
            <div key={key}>
              <dt>{key}</dt>
              <dd>{value}</dd>
            </div>
          ))}
        </dl>
      ) : (
        <p>目录信息不可用。</p>
      )}

      <h2>组件健康</h2>
      {state.health?.checks?.length ? (
        <ul className="checks">
          {state.health.checks.map((check) => (
            <li key={String(check.component)}>
              <span className="check-name">{String(check.component)}</span>
              <span>{String(check.status)}</span>
            </li>
          ))}
        </ul>
      ) : (
        <p>健康检查信息不可用。</p>
      )}

      <p>
        完整诊断可运行 <code>aes system diagnostics</code>；日志位于数据目录的{" "}
        <code>data/logs</code>。
      </p>

      <Link className="back-link" to="/">
        ← 返回首页
      </Link>
    </article>
  );
}
