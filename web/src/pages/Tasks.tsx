import { useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api/client";
import { useApi, useToast } from "../lib/hooks";
import { formatDate } from "../lib/status";
import { ErrorBanner, Loading, ToastStack } from "../components/ui";

export function Tasks() {
  const { data, loading, error, reload } = useApi(() => api.e3ListTasks(), []);
  const { items, push, remove } = useToast();
  const [showCreate, setShowCreate] = useState(false);
  const [projects, setProjects] = useState<Array<{ project_id: string; name: string }>>([]);
  const [projectId, setProjectId] = useState("");
  const [title, setTitle] = useState("");
  const [goal, setGoal] = useState("");
  const [busy, setBusy] = useState(false);

  async function openCreate() {
    try {
      const { projects: list } = await api.listProjects();
      setProjects(list.map((p) => ({ project_id: p.project_id, name: p.name })));
      setShowCreate(true);
    } catch (err) {
      push("err", err instanceof Error ? err.message : "无法加载项目列表");
    }
  }

  async function submit() {
    if (!projectId || !title.trim() || !goal.trim()) {
      push("err", "请选择项目并填写标题与目标");
      return;
    }
    setBusy(true);
    try {
      const { task } = await api.e3CreateTask({ project_id: projectId, title: title.trim(), goal: goal.trim() });
      push("ok", "任务已创建");
      setShowCreate(false);
      setTitle("");
      setGoal("");
      reload();
      void task;
    } catch (err) {
      push("err", err instanceof Error ? err.message : "创建失败");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div>
      <h1 className="page-title">任务</h1>
      <p className="page-subtitle">受控代码任务：计划 → 批准 → 执行 → 审查</p>

      {error && <ErrorBanner message={error} />}
      {loading && !data && <Loading />}
      {!loading && !error && data && (
        <>
          <div className="actions">
            <button className="btn btn-primary" onClick={() => void openCreate()}>
              新建任务
            </button>
          </div>

          {data.tasks.length === 0 ? (
            <div className="empty-state">
              <div className="empty-icon">⚙️</div>
              <p>还没有代码任务</p>
              <p className="muted">新建任务后，AES 会生成计划，并在你批准后按执行配置启动 Agent Host。</p>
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
                        <span className="badge badge-info">{task.status}</span>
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
              <label htmlFor="task-project">项目</label>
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
              <label htmlFor="task-title">标题</label>
              <input id="task-title" className="input" value={title} onChange={(e) => setTitle(e.target.value)} />
            </div>
            <div className="field">
              <label htmlFor="task-goal">目标</label>
              <textarea id="task-goal" className="textarea" rows={4} value={goal} onChange={(e) => setGoal(e.target.value)} />
            </div>
            {error && <ErrorBanner message={error} />}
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
