import { BrowserRouter, NavLink, Route, Routes } from "react-router-dom";
import { ErrorBoundary } from "./components/ErrorBoundary";
import { SessionProvider, useSession } from "./session";
import { Start } from "./pages/Start";
import { Guide } from "./pages/Guide";
import { Diagnostics } from "./pages/Diagnostics";

function Header() {
  return (
    <header className="topbar">
      <NavLink to="/" className="brand" end>
        AES Lab
      </NavLink>
      <nav className="topnav">
        <NavLink to="/guide" end>
          快速开始
        </NavLink>
        <NavLink to="/diagnostics" end>
          诊断信息
        </NavLink>
      </nav>
    </header>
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
        <button className="btn" onClick={retry}>
          重试
        </button>
      </main>
    );
  }
  return (
    <>
      <Header />
      <Routes>
        <Route path="/" element={<Start />} />
        <Route path="/guide" element={<Guide />} />
        <Route path="/diagnostics" element={<Diagnostics />} />
      </Routes>
    </>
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
