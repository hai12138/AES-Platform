import { BrowserRouter, NavLink, Navigate, Route, Routes, useLocation } from "react-router-dom";
import { ErrorBoundary } from "./components/ErrorBoundary";
import { SessionProvider, useSession } from "./session";
import { api, type OnboardingStatus } from "./api/client";
import { Dashboard } from "./pages/Dashboard";
import { Projects } from "./pages/Projects";
import { ProjectImport } from "./pages/ProjectImport";
import { ProjectCreate } from "./pages/ProjectCreate";
import { ProjectDetail } from "./pages/ProjectDetail";
import { Audits } from "./pages/Audits";
import { AuditDetail } from "./pages/AuditDetail";
import { Review } from "./pages/Review";
import { Settings } from "./pages/Settings";
import { Tasks } from "./pages/Tasks";
import { TaskDetail } from "./pages/TaskDetail";
import { Hosts } from "./pages/Hosts";
import { Providers } from "./pages/Providers";
import { ExecutionProfiles } from "./pages/ExecutionProfiles";
import { Welcome } from "./pages/Welcome";
import { useEffect, useState } from "react";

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
        <NavLink to="/projects/create" end>
          创建项目
        </NavLink>
        <NavLink to="/audits" end>
          审计
        </NavLink>
        <NavLink to="/tasks" end>
          任务
        </NavLink>
        <NavLink to="/hosts" end>
          Agent Host
        </NavLink>
        <NavLink to="/providers" end>
          Model Provider
        </NavLink>
        <NavLink to="/execution-profiles" end>
          执行配置
        </NavLink>
        <NavLink to="/settings" end>
          配置中心
        </NavLink>
      </nav>
    </aside>
  );
}

function Shell() {
  const { state, traceId, retry } = useSession();
  const location = useLocation();
  const [onboarding, setOnboarding] = useState<OnboardingStatus | null>(null);

  useEffect(() => {
    if (state !== "READY") return;
    let cancelled = false;
    api
      .onboardingStatus()
      .then((result) => {
        if (!cancelled) setOnboarding(result.onboarding);
      })
      .catch(() => {
        /* onboarding is best-effort; never block the app on it */
      });
    return () => {
      cancelled = true;
    };
  }, [state]);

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

  // First-run: never land on an empty Dashboard. Redirect the root route to
  // the 5-step welcome guide until onboarding is dismissed or a task completes.
  const locallyDismissed =
    typeof window !== "undefined" && window.localStorage.getItem("aes.onboarding.dismissed") === "1";
  if (onboarding?.needed && !locallyDismissed && location.pathname === "/") {
    return <Navigate to="/welcome" replace />;
  }

  return (
    <div className="app-shell">
      <Sidebar />
      <main className="content">
        <div className="content-inner">
          <Routes>
            <Route path="/welcome" element={<Welcome />} />
            <Route path="/" element={<Dashboard />} />
            <Route path="/projects" element={<Projects />} />
            <Route path="/projects/import" element={<ProjectImport />} />
            <Route path="/projects/create" element={<ProjectCreate />} />
            <Route path="/projects/:projectId" element={<ProjectDetail />} />
            <Route path="/audits" element={<Audits />} />
            <Route path="/audits/:auditId" element={<AuditDetail />} />
            <Route path="/audits/:auditId/review" element={<Review />} />
            <Route path="/tasks" element={<Tasks />} />
            <Route path="/tasks/:taskId" element={<TaskDetail />} />
            <Route path="/hosts" element={<Hosts />} />
            <Route path="/providers" element={<Providers />} />
            <Route path="/execution-profiles" element={<ExecutionProfiles />} />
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
