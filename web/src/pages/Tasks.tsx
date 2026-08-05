import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api } from "../api/client";
import { useApi, useToast } from "../lib/hooks";
import { formatDate, taskStatusMeta } from "../lib/status";
import { ErrorBanner, InfoBanner, Loading, ModuleGuide, ToastStack } from "../components/ui";

interface TaskTemplate {
  id: string;
  name: string;
  title: string;
  goal: string;
  files: string;
  test: string;
}

const TEMPLATES: TaskTemplate[] = [
  {
    id: "demo-timeout",
    name: "示例：为 HTTP 客户端设置显式超时",
    title: "为 HTTP 客户端设置显式超时",
    goal: "修改示例项目中的 HTTP 客户端，为 httpx 请求设置明确的连接超时和读取超时，补充对应单元测试，确保测试通过。",
    files: "src/aes_demo/client.py, tests/test_client.py",
    test: "pytest tests -q",
  },
  {
    id: "add-tests",
    name: "补充单元测试",
    title: "补充单元测试",
    goal: "为当前项目新增单元测试，覆盖核心模块，确保测试全部通过。",
    files: "tests",
    test: "pytest tests -q",
  },
  {
    id: "bump-deps",
    name: "升级依赖版本",
    title: "升级依赖版本",
    goal: "将项目依赖升级到目标版本，运行测试确保兼容。",
    files: "pyproject.toml",
    test: "pytest tests -q",
  },
];

const GUIDE_STEPS = [
  "描述目标：用自然语言说明你想让 Agent 做什么",
  "生成计划：AES 生成可审查的执行计划（文件范围 / 测试命令 / 预算）",
  "确认范围：批准计划（未经批准不会执行）",
  "Agent 执行：按执行配置启动 Agent Host 修改代码",
  "查看结果：Diff / 测试 / 审查 / 报告",
];

export function Tasks() {
  const navigate = useNavigate();
  const { data, loading, error, reload } = useApi(() => api.e3ListTasks(), []);
  const { items, push, remove } = useToast();
  const [showCreate, setShowCreate] = useState(false);
  const [projects, setProjects] = useState<Array<{ project_id: string; name: string }>>([]);
  const [projectId, setProjectId] = useState("");
  const [templateId, setTemplateId] = useState("");
  const [title, setTitle] = useState("");
  const [goal, setGoal] = useState("");
  const [files, setFiles] = useState("");
  const [test, setTest] = useState("");
  const [busy, setBusy] = useState(false);
  const [createError, setCreateError] = useState("");

  async function openCreate() {
    try {
      const { projects: list } = await api.listProjects();
      setProjects(list.map((p) => ({ project_id: p.project_id, name: p.name })));
      setCreateError("");
      setShowCreate(true);
    } catch (err) {
      push("err", err instanceof Error ? err.message : "无法加载项目列表");
    }
  }

  function applyTemplate(templateIdValue: string) {
    setTemplateId(templateIdValue);
    const template = TEMPLATES.find((t) => t.id === templateIdValue);
    if (!template) return;
    setTitle(template.title);
    setGoal(template.goal);
    setFiles(template.files);
    setTest(template.test);
  }

  async function submit() {
    if (!projectId || !title.trim() || !goal.trim()) {
      setCreateError("请选择项目并填写标题与目标");
      return;
    }
    setBusy(true);
    setCreateError("");
    try {
      const filesAllowed = files
        .split(",")
        .map((part) => part.trim())
        .filter(Boolean);
      const { task } = await api.e3CreateTask({
        project_id: projectId,
        title: title.trim(),
        goal: goal.trim(),
        files_allowed: filesAllowed.length ? filesAllowed : undefined,
        test_command: test.trim() || undefined,
      });
      push("ok", "任务已创建，下一步：生成计划");
      setShowCreate(false);
      setTitle("");
      setGoal("");
      setFiles("");
      setTest("");
      setTemplateId("");
      reload();
      navigate(`/tasks/${task.task_id}`);
    } catch (err) {
      setCreateError(err instanceof Error ? err.message : "创建失败");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div>
      <h1 className="page-title">任务</h1>
      <p className="page-subtitle">受控代码任务：描述目标 → 生成计划 → 确认范围 → Agent 执行 → 查看结果</p>

      <ModuleGuide
        title="任务治理闭环"
        when="需要让 Coding Agent 修改代码时"
        affects="文件范围、测试命令、预算、执行方案与最终验收"
        beginner="新建任务 → 生成计划 → 批准计划 → 启动执行；任务不会自动完成，需经独立审查与你最终批准。"
      >
        <p>
          任务是治理闭环的核心：AES 监督执行、独立测试、独立审查并保护完成状态；
          Coding Agent 无法自决完成，最终由你批准。状态如「待最终批准」会给出下一步操作。
        </p>
      </ModuleGuide>

      {error && <ErrorBanner message={error} />}
      {loading && !data && <Loading />}
      {!loading && !error && data && (
        <>
          {data.tasks.length === 0 && (
            <InfoBanner className="mb-4">
              <strong>第一次使用？</strong> 按以下 5 步完成你的第一个任务：
              <ol style={{ margin: "0.5rem 0 0 1.25rem" }}>
                {GUIDE_STEPS.map((step) => (
                  <li key={step}>{step}</li>
                ))}
              </ol>
            </InfoBanner>
          )}

          <div className="actions">
            <button className="btn btn-primary" onClick={() => void openCreate()}>
              新建任务
            </button>
            <Link className="btn btn-secondary" to="/projects/create">
              创建新项目
            </Link>
          </div>

          {data.tasks.length === 0 ? (
            <div className="empty-state">
              <div className="empty-icon">⚙️</div>
              <p>还没有代码任务</p>
              <p className="muted">
                点击「新建任务」：选择项目、套用模板或用自然语言描述目标，
                然后生成计划并批准执行。任务执行会展示事件、Diff、测试、审查与报告。
              </p>
              <div className="actions" style={{ marginTop: "0.75rem" }}>
                <button className="btn btn-primary" onClick={() => void openCreate()}>
                  新建任务
                </button>
              </div>
            </div>
          ) : (
            <div className="table-wrap">
              <table className="data">
                <thead>
                  <tr>
                    <th>任务</th>
                    <th>项目</th>
                    <th>状态</th>
                    <th>创建时间</th>
                    <th>操作</th>
                  </tr>
                </thead>
                <tbody>
                  {data.tasks.map((task) => (
                    <tr key={task.task_id}>
                      <td>
                        <Link className="link" to={`/tasks/${task.task_id}`}>
                          {task.title}
                        </Link>
                      </td>
                      <td className="mono">{task.project_id.slice(0, 16)}</td>
                      <td>
                        <span className={`badge badge-${taskStatusMeta(task.status).tone}`}>
                          {taskStatusMeta(task.status).label}
                        </span>
                      </td>
                      <td>{formatDate(task.created_at as unknown as string)}</td>
                      <td>
                        <Link className="btn btn-sm btn-secondary" to={`/tasks/${task.task_id}`}>
                          打开
                        </Link>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </>
      )}

      {showCreate && (
        <div className="dialog-backdrop" onClick={() => setShowCreate(false)}>
          <div className="dialog" role="dialog" aria-modal="true" onClick={(e) => e.stopPropagation()}>
            <h3>新建任务</h3>
            <div className="field">
              <label htmlFor="task-project">项目 *</label>
              <select id="task-project" className="select" value={projectId} onChange={(e) => setProjectId(e.target.value)}>
                <option value="">选择项目…</option>
                {projects.map((p) => (
                  <option key={p.project_id} value={p.project_id}>
                    {p.name}
                  </option>
                ))}
              </select>
            </div>
            <div className="field">
              <label htmlFor="task-template">任务模板（可选，可修改）</label>
              <select id="task-template" className="select" value={templateId} onChange={(e) => applyTemplate(e.target.value)}>
                <option value="">不使用模板，手动填写</option>
                {TEMPLATES.map((template) => (
                  <option key={template.id} value={template.id}>
                    {template.name}
                  </option>
                ))}
              </select>
            </div>
            <div className="field">
              <label htmlFor="task-title">标题 *</label>
              <input id="task-title" className="input" value={title} onChange={(e) => setTitle(e.target.value)} />
            </div>
            <div className="field">
              <label htmlFor="task-goal">目标（自然语言）*</label>
              <textarea id="task-goal" className="textarea" rows={4} value={goal} onChange={(e) => setGoal(e.target.value)} />
              <p className="hint">例如：为 HTTP 客户端设置显式超时并补充测试。</p>
            </div>
            <div className="field">
              <label htmlFor="task-files">允许修改的文件（逗号分隔，可留空使用默认）</label>
              <input id="task-files" className="input" value={files} onChange={(e) => setFiles(e.target.value)} placeholder="src/aes_demo/client.py, tests/test_client.py" />
            </div>
            <div className="field">
              <label htmlFor="task-test">测试命令</label>
              <input id="task-test" className="input" value={test} onChange={(e) => setTest(e.target.value)} placeholder="pytest tests -q" />
            </div>
            {createError && <ErrorBanner message={createError} />}
            <div className="dialog-actions">
              <button className="btn btn-secondary" onClick={() => setShowCreate(false)} disabled={busy}>
                取消
              </button>
              <button className="btn btn-primary" onClick={() => void submit()} disabled={busy}>
                {busy ? "创建中…" : "创建任务"}
              </button>
            </div>
          </div>
        </div>
      )}
      <ToastStack items={items} onRemove={remove} />
    </div>
  );
}
