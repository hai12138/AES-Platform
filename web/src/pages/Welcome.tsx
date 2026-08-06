import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { api, type OnboardingStatus } from "../api/client";
import { useApi, useToast } from "../lib/hooks";
import { Badge, Card, ErrorBanner, Loading, ToastStack } from "../components/ui";

/** First-run experience: guided 5-step path for a brand-new user. */
export function Welcome() {
  const navigate = useNavigate();
  const { data, loading, error, reload } = useApi(() => api.onboardingStatus(), []);
  const { items, push, remove } = useToast();
  const [busy, setBusy] = useState("");

  async function runDemoProject() {
    setBusy("project");
    try {
      const { project } = await api.createDemoProject();
      push("ok", "体验项目已创建并导入");
      reload();
      navigate(`/projects/${project.project_id}`);
    } catch (err) {
      push("err", err instanceof Error ? err.message : "创建体验项目失败");
    } finally {
      setBusy("");
    }
  }

  async function runDemoExperience() {
    setBusy("project");
    try {
      const result = await api.demoExperience();
      push("ok", "示例项目已创建、导入并完成审计");
      reload();
      navigate(`/audits/${result.audit.audit_id}`);
    } catch (err) {
      push("err", err instanceof Error ? err.message : "开始示例体验失败");
    } finally {
      setBusy("");
    }
  }

  async function dismiss() {
    setBusy("dismiss");
    try {
      await api.dismissOnboarding();
      window.localStorage.setItem("aes.onboarding.dismissed", "1");
      push("ok", "已跳过引导，随时可在首页回到引导");
      navigate("/");
    } catch (err) {
      push("err", err instanceof Error ? err.message : "操作失败");
    } finally {
      setBusy("");
    }
  }

  const onboarding: OnboardingStatus | null = data?.onboarding ?? null;

  return (
    <div className="content-inner">
      <div className="welcome-hero">
        <h1 className="page-title">欢迎使用 AES Lab</h1>
        <p className="page-subtitle">
          完成以下 5 步，开始你的第一次 Agent Coding 体验。
        </p>
      </div>

      {error && <ErrorBanner message={error} />}
      {loading && !onboarding && <Loading />}

      {onboarding && (
        <>
          <div className="grid">
            {onboarding.steps.map((step, index) => (
              <Card key={step.key} title={`${index + 1}. ${step.label}`}>
                <p className="muted">{step.description}</p>
                {step.detail && !step.done && (
                  <p className="hint" style={{ marginTop: "0.25rem" }}>{step.detail}</p>
                )}
                <p style={{ marginTop: "0.5rem" }}>
                  <Badge label={step.done ? "已完成" : "待完成"} tone={step.done ? "ok" : "info"} />
                </p>
                <div className="actions" style={{ marginTop: "0.75rem" }}>
                  {step.key === "project" ? (
                    <>
                      <button
                        className="btn btn-sm btn-primary"
                        onClick={() => void runDemoExperience()}
                        disabled={busy === "project" || step.done}
                      >
                        {busy === "project" ? "体验中…" : step.done ? "已体验" : "开始示例体验"}
                      </button>
                      {!step.done && (
                        <button
                          className="btn btn-sm btn-ghost"
                          onClick={() => void runDemoProject()}
                          disabled={busy !== ""}
                        >
                          仅创建并导入
                        </button>
                      )}
                    </>
                  ) : (
                    <button
                      className="btn btn-sm btn-secondary"
                      onClick={() => navigate(step.href)}
                      disabled={busy !== ""}
                    >
                      {step.action}
                    </button>
                  )}
                </div>
              </Card>
            ))}
          </div>

          <div className="actions mt-4">
            <button className="btn btn-ghost" onClick={() => void dismiss()} disabled={busy === "dismiss"}>
              稍后完成（进入首页）
            </button>
          </div>
        </>
      )}
      <ToastStack items={items} onRemove={remove} />
    </div>
  );
}
