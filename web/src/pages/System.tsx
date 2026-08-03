import { useEffect, useState } from "react";
import { api, type HealthResponse } from "../api/client";

export function System() {
  const [health, setHealth] = useState<HealthResponse | null>(null);

  useEffect(() => {
    api.health().then(setHealth).catch(() => undefined);
  }, []);

  return (
    <main>
      <h1>系统</h1>
      {health && (
        <ul>
          {health.checks.map((check) => (
            <li key={check.component}>
              {check.component}: {check.status}
            </li>
          ))}
        </ul>
      )}
    </main>
  );
}
