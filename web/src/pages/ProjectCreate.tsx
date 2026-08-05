import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api, type ArchitectureProposal, type PlanningModelStatus } from "../api/client";
import { useToast } from "../lib/hooks";
import { Badge, Card, Dialog, ErrorBanner, InfoBanner, ToastStack } from "../components/ui";

const EXAMPLE = "创建一个 Python FastAPI 项目，包含用户登录、JWT、PostgreSQL、Docker 和基础测试。";

function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <div className="arch-section">
      <h4 className="section-title">{title}</h4>
      {children}
    </div>
  );
}

export function ProjectCreate() {
  const navigate = useNavigate();
  const { items, push, remove } = useToast();
  const [prompt, setPrompt] = useState("");
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const [proposal, setProposal] = useState<ArchitectureProposal | null>(null);
  const [target, setTarget] = useState("");
  const [pythonRuntime, setPythonRuntime] = useState("");
  const [created, setCreated] = useState<{ project_id: string } | null>(null);

  // AES 规划模型可用性诊断 (S13 §4): never silently degrade to the template.
  const [diagnosis, setDiagnosis] = useState<PlanningModelStatus | null>(null);
  const [templateConfirm, setTemplateConfirm] = useState(false);

  useEffect(() => {
    let cancelled = false;
    api
      .e3PlanningModelStatus()
      .then((status) => {
        if (!cancelled) setDiagnosis(status);
      })
      .catch(() => {
        /* diagnosis is best-effort; generation still runs */
      });
    return () => {
      cancelled = true;
    };
  }, []);

  async function generate() {
    if (!prompt.trim()) {
      setError("请先描述你的项目需求");
      return;
    }
    if (diagnosis && !diagnosis.available) {
      // Planning model is unusable — require an explicit choice instead of
      // silently using the built-in template.
      setTemplateConfirm(true);
      return;
    }
    await runGenerate();
  }

  async function runGenerate() {
    setBusy("generate");
    setError("");
    try {
      const result = await api.projectGenerate(prompt.trim());
      setProposal(result);
      if (!target) {
        const { workspace } = await api.projectWorkspace();
        setTarget(`${workspace}\\${prompt.trim().slice(0, 16).replace(/[^\w一-龥-]/g, "") || "new-project"}`);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "生成失败");
    } finally {
      setBusy("");
    }
  }

  async function approve() {
    if (!proposal || !target.trim()) {
      setError("请确认目标目录");
      return;
    }
    setBusy("create");
    setError("");
    try {
      const result = await api.projectCreate(
        prompt.trim(),
        proposal.architecture,
        target.trim(),
        { python_runtime: pythonRuntime.trim() || undefined },
      );
      setCreated(result.project);
      push("ok", "项目已创建并导入 AES");
      navigate(`/projects/${result.project.project_id}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "创建失败");
    } finally {
      setBusy("");
    }
  }

  const arch = proposal?.architecture;

  return (
    <div className="content-inner">
      <h1 className="page-title">创建新项目</h1>
      <p className="page-subtitle">
        用自然语言描述你的项目，AES 先生成可审查的架构方案，你批准后才开始写文件。
      </p>

      {diagnosis && !diagnosis.available && (
        <Card className="mb-4">
          <p className="error-banner" style={{ marginBottom: "0.5rem" }}>
            当前未配置可用的 AES 规划模型。
          </p>
          <p className="muted">
            这不代表 Coding Agent 无法使用模型。
            你可以：1. 前往模型服务配置并测试；2. 明确选择使用内置模板；3. 取消生成。
          </p>
          {diagnosis.failed_connections.length > 0 && (
            <p className="muted">
              未就绪连接：{" "}
              {diagnosis.failed_connections
                .map((c) => `${c.name}（${c.status}）`)
                .join("、")}
            </p>
          )}
          <div className="actions" style={{ margin: "0.5rem 0 0" }}>
            <Link className="btn btn-sm btn-secondary" to="/providers">
              立即配置模型服务
            </Link>
            <span className="hint">
              使用内置模板会在方案中持续标记生成来源，不会静默替换。
            </span>
          </div>
        </Card>
      )}

      <Card title="1. 描述需求">
        <InfoBanner>
          例如：<span className="mono">{EXAMPLE}</span>
        </InfoBanner>
        <div className="field">
          <label htmlFor="create-prompt">项目需求</label>
          <textarea
            id="create-prompt"
            className="textarea"
            rows={4}
            placeholder="描述你希望创建的项目：技术栈、功能、数据库、部署方式等…"
            value={prompt}
            onChange={(event) => setPrompt(event.target.value)}
            disabled={busy !== ""}
          />
        </div>
        {error && <ErrorBanner message={error} />}
        <div className="actions">
          <button
            className="btn btn-primary"
            onClick={() => void generate()}
            disabled={busy === "generate" || busy === "create"}
          >
            {busy === "generate" ? "生成中…" : "生成架构方案"}
          </button>
          <Link className="btn btn-ghost" to="/projects">
            返回项目列表
          </Link>
        </div>
      </Card>

      {proposal && arch && (
        <Card title="2. 架构方案（可审查）" className="mt-4">
          <p className="hint">
            生成来源：
            {proposal.source === "model" ? `模型（${proposal.provider_type ?? ""}）` : "内置模板"} · {proposal.reason}
          </p>

          <Section title="项目目标">
            <p>{arch.goal}</p>
          </Section>

          <Section title="技术栈">
            <div className="tags">
              {arch.tech_stack.map((tech) => (
                <Badge key={tech} label={tech} tone="info" />
              ))}
            </div>
          </Section>

          <Section title="模块划分">
            <ul className="checks">
              {arch.modules.map((module) => (
                <li key={module.name}>
                  <span className="check-name">{module.name}</span> · {module.purpose}
                </li>
              ))}
            </ul>
          </Section>

          <Section title="目录结构">
            <pre className="finding-evidence">{arch.directory_structure.join("\n")}</pre>
          </Section>

          {arch.data_models.length > 0 && (
            <Section title="数据模型">
              {arch.data_models.map((model) => (
                <div key={model.name} className="finding">
                  <p>
                    <strong>{model.name}</strong>
                  </p>
                  <ul className="checks">
                    {model.fields.map((field) => (
                      <li key={field.name}>
                        <span className="check-name">
                          {field.name}（{field.type}）
                        </span>{" "}
                        · {field.description}
                      </li>
                    ))}
                  </ul>
                </div>
              ))}
            </Section>
          )}

          {arch.api_design.length > 0 && (
            <Section title="API 设计">
              <ul className="checks">
                {arch.api_design.map((endpoint) => (
                  <li key={`${endpoint.method}-${endpoint.path}`}>
                    <span className="check-name">
                      {endpoint.method} {endpoint.path}
                    </span>{" "}
                    · {endpoint.purpose}
                  </li>
                ))}
              </ul>
            </Section>
          )}

          <Section title="安全方案">
            <ul className="checks">
              {arch.security_plan.map((item) => (
                <li key={item}>
                  <span className="check-name">{item}</span>
                </li>
              ))}
            </ul>
          </Section>

          <Section title="测试方案">
            <ul className="checks">
              {arch.testing_plan.map((item) => (
                <li key={item}>
                  <span className="check-name">{item}</span>
                </li>
              ))}
            </ul>
          </Section>

          <Section title="部署方案">
            <ul className="checks">
              {arch.deployment_plan.map((item) => (
                <li key={item}>
                  <span className="check-name">{item}</span>
                </li>
              ))}
            </ul>
          </Section>

          <Section title="实施步骤">
            <ol>
              {arch.implementation_steps.map((step, index) => (
                <li key={index}>{step}</li>
              ))}
            </ol>
          </Section>

          <Section title="里程碑">
            <ol>
              {(arch.milestones ?? []).map((milestone, index) => (
                <li key={index}>{milestone}</li>
              ))}
            </ol>
          </Section>

          <Section title="验收标准（逐项可验证）">
            <ul className="checks">
              {(arch.acceptance_criteria ?? []).map((criterion) => (
                <li key={criterion}>
                  <span className="check-name">✓ {criterion}</span>
                </li>
              ))}
            </ul>
            <p className="hint">
              批准后 AES 创建受控任务并调度真实 Coding Agent 在指定目录创建全部文件；
              AES 只创建 .aes 控制文件，不直接写业务代码。
            </p>
          </Section>

          <Section title="风险与待确认项">
            <ul className="checks">
              {arch.risks.map((risk) => (
                <li key={risk.risk}>
                  <span className="check-name">⚠ {risk.risk}</span> · 应对：{risk.mitigation}
                </li>
              ))}
              {arch.open_questions.map((question) => (
                <li key={question}>
                  <span className="check-name">? {question}</span>
                </li>
              ))}
            </ul>
          </Section>

          <div className="field">
            <label htmlFor="create-target">3. 项目创建目录（批准前不写任何文件）</label>
            <input
              id="create-target"
              className="input"
              value={target}
              onChange={(event) => setTarget(event.target.value)}
              disabled={busy === "create"}
            />
            <p className="hint">
              目录必须为空且不在系统目录内。AES 创建后会导入并生成首个任务，不会自动 Commit / Push。
            </p>
          </div>

          <div className="field">
            <label htmlFor="create-python">项目 Python 解释器路径（可选）</label>
            <input
              id="create-python"
              className="input"
              placeholder="如 C:\\path\\to\\python.exe（打包版测试执行优先使用）"
              value={pythonRuntime}
              onChange={(event) => setPythonRuntime(event.target.value)}
              disabled={busy === "create"}
            />
            <p className="hint">
              留空则按「项目 .venv → 配置的 Python Runtime → PATH 探测」自动解析。
            </p>
          </div>

          {error && <ErrorBanner message={error} />}

          <div className="actions">
            <button
              className="btn btn-primary"
              onClick={() => void approve()}
              disabled={busy === "create"}
            >
              {busy === "create" ? "创建中…" : "批准架构并创建项目"}
            </button>
            <button
              className="btn btn-secondary"
              onClick={() => void generate()}
              disabled={busy === "generate"}
            >
              {busy === "generate" ? "重新生成中…" : "重新生成"}
            </button>
            <button
              className="btn btn-ghost"
              onClick={() => {
                setProposal(null);
                setError("");
              }}
              disabled={busy !== ""}
            >
              修改需求
            </button>
          </div>
        </Card>
      )}

      {created && (
        <Card title="项目已创建" className="mt-4">
          <p>
            项目 <span className="mono">{created.project_id}</span> 已导入 AES。
            可在任务页面查看自动创建的首个任务。
          </p>
          <Link className="btn btn-secondary" to={`/projects/${created.project_id}`}>
            打开项目
          </Link>
        </Card>
      )}

      {/* -------- 规划模型不可用：明确选择使用模板 -------- */}
      {templateConfirm && (
        <Dialog
          title="当前未配置可用的 AES 规划模型"
          onCancel={() => setTemplateConfirm(false)}
          onConfirm={() => {
            setTemplateConfirm(false);
            void runGenerate();
          }}
          confirmLabel="我明确选择使用内置模板"
        >
          <p className="muted">
            这不代表 Coding Agent 无法使用模型。你可以：前往模型服务配置并测试；
            或明确选择使用内置模板生成架构方案（方案会持续标记生成来源为「内置模板」）。
          </p>
          <div className="actions" style={{ margin: "0.75rem 0 0" }}>
            <Link
              className="btn btn-sm btn-secondary"
              to="/providers"
              onClick={() => setTemplateConfirm(false)}
            >
              前往模型服务配置
            </Link>
          </div>
        </Dialog>
      )}

      <ToastStack items={items} onRemove={remove} />
    </div>
  );
}
