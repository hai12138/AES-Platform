import { useEffect, useState } from "react";
import { api, type SystemInfo } from "../api/client";

export function Setup() {
  const [info, setInfo] = useState<SystemInfo | null>(null);

  useEffect(() => {
    api.systemInfo().then(setInfo).catch(() => undefined);
  }, []);

  return (
    <main>
      <h1>首次设置</h1>
      {info && (
        <p>
          产品版本 {info.product_version}，Schema {info.schema_version}，运行模式 {info.mode}
        </p>
      )}
      <p>离线初始化：检测平台与目录权限 → 初始化数据库 → 内置数据 → 系统诊断 → 启动 Web UI。</p>
    </main>
  );
}
