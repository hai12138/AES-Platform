import { useEffect, useState } from "react";
import { api } from "../api/client";

export function Hosts() {
  const [ops, setOps] = useState<number>(0);

  useEffect(() => {
    api.operations().then((data) => setOps(data.operations.length)).catch(() => undefined);
  }, []);

  return (
    <main>
      <h1>MCP 与开发工具</h1>
      <p>当前操作数：{ops}</p>
      <p>Host 探测、能力矩阵、集成计划与安装均在经批准后通过 Adapter 执行。</p>
    </main>
  );
}
