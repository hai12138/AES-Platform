import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api } from "../api/client";
import { useToast } from "../lib/hooks";
import { Card, InfoBanner, ToastStack } from "../components/ui";

export function ProjectImport() {
  const navigate = useNavigate();
  const { items, push, remove } = useToast();
  const [path, setPath] = useState("");
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");

  async function submit() {
    if (!path.trim()) {
      setError("请输入项目绝对路径");
      return;
    }
    setBusy("path");
    setError("");
    try {
      const { project } = await api.importProject(path.trim());
      push("ok", "项目已导入");
      navigate(`/projects/${project.project_id}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "导入失败");
    } finally {
      setBusy("");
    }
  }

  async function createDemo() {
    setBusy("demo");
    setError("");
    try {
      const { project } = await api.createDemoProject();
      push("ok", "体验项目已创建并导入");
      navigate(`/projects/${project.project_id}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "创建体验项目失败");
    } finally {
      setBusy("");
    }
  }

  return (
    <div className="content-inner">
      <h1 className="page-title">导入项目</h1>
      <p className="page-subtitle">创建一个体验项目，或导入本地项目目录</p>

      <Card title="体验项目（推荐）" className="mb-4">
        <p className="muted">
          如果你还没有自己的项目，AES 可以为你创建一个示例项目：一个最小的
          Python HTTP 客户端，内含一个「设置显式超时」的体验任务。
        </p>
        <div className="actions" style={{ marginTop: "0.75rem" }}>
          <button className="btn btn-primary" onClick={() => void createDemo()} disabled={busy !== ""}>
            {busy === "demo" ? "创建中…" : "创建体验项目"}
          </button>
        </div>
      </Card>

      <Card title="导入本地项目">
        <InfoBanner>
          浏览器无法直接浏览你的本地磁盘。请粘贴项目的<strong>绝对路径</strong>
          （例如 <code className="mono">C:\Users\you\projects\my-agent</code>）。
          导入会扫描项目并建立清单，不会修改源码。
        </InfoBanner>
        <div className="field">
          <label htmlFor="project-path">项目绝对路径</label>
          <input
            id="project-path"
            className="input"
            placeholder="C:\Users\you\projects\my-agent"
            value={path}
            onChange={(event) => setPath(event.target.value)}
            onKeyDown={(event) => {
              if (event.key === "Enter") void submit();
            }}
            disabled={busy === "path"}
          />
          <p className="hint">路径必须存在、是目录且可读。</p>
        </div>
        {error && <div className="error-banner">{error}</div>}
        <div className="actions">
          <button className="btn btn-secondary" onClick={() => void submit()} disabled={busy !== ""}>
            {busy === "path" ? "导入中…" : "导入项目"}
          </button>
          <Link className="btn btn-ghost" to="/projects">
            返回项目列表
          </Link>
        </div>
      </Card>
      <ToastStack items={items} onRemove={remove} />
    </div>
  );
}
