import { Component, type ErrorInfo, type ReactNode } from "react";

interface Props {
  children: ReactNode;
}

interface State {
  hasError: boolean;
  traceId: string;
}

export class ErrorBoundary extends Component<Props, State> {
  state: State = { hasError: false, traceId: "" };

  static getDerivedStateFromError(): Partial<State> {
    return { hasError: true, traceId: `TRC-${Date.now().toString(16)}` };
  }

  componentDidCatch(error: Error, info: ErrorInfo): void {
    console.error("UI error boundary", error, info);
  }

  render(): ReactNode {
    if (this.state.hasError) {
      return (
        <main style={{ padding: "2rem" }}>
          <h1>页面出现错误</h1>
          <p>trace_id：{this.state.traceId}</p>
          <p>请使用诊断日志中的安全摘要排查问题。不会显示技术堆栈。</p>
          <button onClick={() => this.setState({ hasError: false })}>重试</button>
        </main>
      );
    }
    return this.props.children;
  }
}
