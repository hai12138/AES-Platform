import { BrowserRouter, NavLink, Route, Routes } from "react-router-dom";
import { ErrorBoundary } from "./components/ErrorBoundary";
import { Dashboard } from "./pages/Dashboard";
import { Setup } from "./pages/Setup";
import { Standards } from "./pages/Standards";
import { Projects } from "./pages/Projects";
import { Skills } from "./pages/Skills";
import { Hosts } from "./pages/Hosts";
import { System } from "./pages/System";
import { SessionProvider, useSession } from "./session";

function Nav() {
  const links = [
    ["/", "仪表盘"],
    ["/setup", "首次设置"],
    ["/standards", "标准"],
    ["/projects", "项目"],
    ["/skills", "技能"],
    ["/hosts", "MCP 与工具"],
    ["/system", "系统"],
  ] as const;
  return (
    <nav>
      <ul style={{ display: "flex", gap: "1rem", listStyle: "none" }}>
        {links.map(([to, label]) => (
          <li key={to}>
            <NavLink to={to} end={to === "/"}>
              {label}
            </NavLink>
          </li>
        ))}
      </ul>
    </nav>
  );
}

function RoutedApp() {
  const { state, traceId } = useSession();
  if (state === "UNKNOWN" || state === "BOOTSTRAPPING") {
    return <main style={{ padding: "2rem" }}>正在初始化本地会话…</main>;
  }
  if (state === "BLOCKED" || state === "ERROR") {
    return (
      <main style={{ padding: "2rem" }}>
        <h1>无法建立本地会话</h1>
        <p>trace_id：{traceId}</p>
        <p>请检查本地服务状态，或查看系统诊断日志中的安全摘要。</p>
      </main>
    );
  }
  return (
    <>
      <Nav />
      <Routes>
        <Route path="/" element={<Dashboard />} />
        <Route path="/setup" element={<Setup />} />
        <Route path="/standards" element={<Standards />} />
        <Route path="/projects" element={<Projects />} />
        <Route path="/skills" element={<Skills />} />
        <Route path="/hosts" element={<Hosts />} />
        <Route path="/system" element={<System />} />
      </Routes>
    </>
  );
}

export default function App() {
  return (
    <ErrorBoundary>
      <BrowserRouter>
        <SessionProvider>
          <RoutedApp />
        </SessionProvider>
      </BrowserRouter>
    </ErrorBoundary>
  );
}
