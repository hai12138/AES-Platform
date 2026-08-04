import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api, type HealthResponse, type SystemInfo } from "../api/client";

interface SetupStatus {
  initialized: boolean;
  product_version: string;
  mode: string;
  health: string;
}

const KEY_CHECKS = ["data_dir", "logs_dir", "database", "web_assets"] as const;

function statusBadge(text: string): string {
  if (text === "OK") return "badge badge-ok";
  if (text === "ERROR" || text === "FAILED") return "badge badge-err";
  return "badge badge-warn";
}

export function Start() {
  const [info, setInfo] = useState<SystemInfo | null>(null);
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [setup, setSetup] = useState<SetupStatus | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    let cancelled = false;
    Promise.allSettled([api.systemInfo(), api.health(), api.setupStatus()]).then(
      ([infoResult, healthResult, setupResult]) => {
        if (cancelled) return;
        if (infoResult.status === "fulfilled") setInfo(infoResult.value);
        if (healthResult.status === "fulfilled") setHealth(healthResult.value);
        if (setupResult.status === "fulfilled") setSetup(setupResult.value);
        if (
          infoResult.status === "rejected" &&
          healthResult.status === "rejected" &&
          setupResult.status === "rejected"
        ) {
          setError("无法连接本地后端，请确认 AES Lab 正在运行。");
        }
      },
    );
    return () => {
      cancelled = true;
    };
  }, []);

  const version = info?.product_version ?? setup?.product_version ?? "—";
  const mode = info?.mode ?? setup?.mode ?? "—";
  const overall = health?.status ?? "—";

  return (
    <div className="wrap">
      <div className="hero">
        <h1>AES Lab</h1>
        <p className="subtitle">Agent Engineering Standard Laboratory</p>
      </div>

      {error && <div className="error-banner">{error}</div>}

      <div className="grid">
        <section className="card">
          <h2>产品</h2>
          <dl className="kv">
            <dt>版本</dt>
            <dd>{version}</dd>
            <dt>运行模式</dt>
            <dd>{mode}</dd>
            <dt>后端状态</dt>
            <dd>
              <span className={statusBadge(overall)}>{overall}</span>
            </dd>
          </dl>
        </section>

        <section className="card">
          <h2>工作区</h2>
          <dl className="kv">
            <dt>初始化</dt>
            <dd>
              <span className={statusBadge(setup ? (setup.initialized ? "OK" : "ERROR") : "…")}>
                {setup ? (setup.initialized ? "已就绪" : "待初始化") : "…"}
              </span>
            </dd>
            <dt>健康</dt>
            <dd>
              <span className={statusBadge(setup?.health ?? "…")}>{setup?.health ?? "…"}</span>
            </dd>
          </dl>
        </section>

        <section className="card">
          <h2>关键组件</h2>
          {health ? (
            <ul className="checks">
              {KEY_CHECKS.map((name) => {
                const check = health.checks.find((item) => item.component === name);
                if (!check) return null;
                return (
                  <li key={name}>
                    <span className="check-name">{name}</span>
                    <span className={statusBadge(check.status)}>{check.status}</span>
                  </li>
                );
              })}
            </ul>
          ) : (
            <p className="subtitle">健康检查尚未返回</p>
          )}
        </section>
      </div>

      <h2 className="subtitle">从哪开始</h2>
      <div className="entries">
        <Link className="entry" to="/guide">
          <strong>快速开始</strong>
          <span>查看启动、初始化与常用命令。</span>
        </Link>
        <Link className="entry" to="/guide#import">
          <strong>导入项目说明</strong>
          <span>了解如何导入示例项目并运行审核。</span>
        </Link>
        <Link className="entry" to="/diagnostics">
          <strong>打开诊断信息</strong>
          <span>查看运行模式、目录与组件状态。</span>
        </Link>
      </div>
    </div>
  );
}
