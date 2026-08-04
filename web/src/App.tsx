import { BrowserRouter, NavLink, Route, Routes } from "react-router-dom";
import { ErrorBoundary } from "./components/ErrorBoundary";
import { SessionProvider, useSession } from "./session";
import { Dashboard } from "./pages/Dashboard";
import { Projects } from "./pages/Projects";
import { ProjectImport } from "./pages/ProjectImport";
import { ProjectDetail } from "./pages/ProjectDetail";
import { Audits } from "./pages/Audits";
import { AuditDetail } from "./pages/AuditDetail";
import { Review } from "./pages/Review";
import { Settings } from "./pages/Settings";

function Sidebar() {
  return (
    <aside className="sidebar">
      <NavLink to="/" className="brand" end>
        AES Lab
        <small>Agent Engineering Standard Lab</small>
      </NavLink>
      <nav>
        <NavLink to="/" end>
          首页
        </NavLink>
        <NavLink to="/projects" end>
          项目
        </NavLink>
        <NavLink to="/audits" end>
          审计
        </NavLink>
        <NavLink to="/settings" end>
          设置与诊断
        </NavLink>
      </nav>
    </aside>
  );
}

function Shell() {
  const { state, traceId, retry } = useSession();
  if (state === "UNKNOWN" || state === "BOOTSTRAPPING") {
    return <main className="session-screen">正在初始化本地会话…</main>;
  }
  if (state === "BLOCKED" || state === "ERROR") {
    return (
      <main className="session-screen session-error">
        <h1>无法建立本地会话</h1>
        <p>trace_id：{traceId}</p>
        <p>请确认本地服务正在运行，或查看日志中的安全摘要。</p>
        <button className="btn btn-primary" onClick={retry}>
          重试
        </button>
      </main>
    );
  }
  return (
    <div className="app-shell">
      <Sidebar />
      <main className="content">
        <div className="content-inner">
          <Routes>
            <Route path="/" element={<Dashboard />} />
            <Route path="/projects" element={<Projects />} />
            <Route path="/projects/import" element={<ProjectImport />} />
            <Route path="/projects/:projectId" element={<ProjectDetail />} />
            <Route path="/audits" element={<Audits />} />
            <Route path="/audits/:auditId" element={<AuditDetail />} />
            <Route path="/audits/:auditId/review" element={<Review />} />
            <Route path="/settings" element={<Settings />} />
            <Route path="*" element={<Dashboard />} />
          </Routes>
        </div>
      </main>
    </div>
  );
}

export default function App() {
  return (
    <ErrorBoundary>
      <BrowserRouter>
        <SessionProvider>
          <Shell />
        </SessionProvider>
      </BrowserRouter>
    </ErrorBoundary>
  );
}
