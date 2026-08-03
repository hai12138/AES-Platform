import { useEffect, useState } from "react";
import { api } from "../api/client";

export function Projects() {
  const [items, setItems] = useState<Array<Record<string, unknown>>>([]);

  useEffect(() => {
    api.projects().then((page) => setItems(page.items)).catch(() => undefined);
  }, []);

  return (
    <main>
      <h1>项目</h1>
      <ul>
        {items.map((project) => (
          <li key={String(project.project_id ?? project.intent_id ?? "unknown")}>
            {String(project.title ?? project.project_id ?? "")}
          </li>
        ))}
      </ul>
    </main>
  );
}
