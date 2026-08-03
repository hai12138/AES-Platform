import { useEffect, useState } from "react";
import { api, type DashboardData } from "../api/client";

export function Dashboard() {
  const [data, setData] = useState<DashboardData | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    api
      .dashboard()
      .then(setData)
      .catch((err: Error) => setError(err.message));
  }, []);

  return (
    <main>
      <h1>仪表盘</h1>
      {error && <p style={{ color: "red" }}>{error}</p>}
      {data && (
        <dl>
          <dt>产品版本</dt>
          <dd>{data.version}</dd>
          <dt>Schema 版本</dt>
          <dd>{data.schema_version}</dd>
          <dt>Standard Release</dt>
          <dd>{data.standard_release}</dd>
          <dt>项目数</dt>
          <dd>{data.projects}</dd>
          <dt>操作数</dt>
          <dd>{data.operations}</dd>
          <dt>备份数</dt>
          <dd>{data.backups}</dd>
        </dl>
      )}
    </main>
  );
}
