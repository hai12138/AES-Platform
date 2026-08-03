import { useEffect, useState } from "react";
import { api } from "../api/client";

export function Skills() {
  const [items, setItems] = useState<Array<Record<string, unknown>>>([]);

  useEffect(() => {
    api.skills().then((page) => setItems(page.items)).catch(() => undefined);
  }, []);

  return (
    <main>
      <h1>技能</h1>
      <ul>
        {items.map((skill) => (
          <li key={String(skill.skill_id ?? "unknown")}>{String(skill.title ?? skill.skill_id ?? "")}</li>
        ))}
      </ul>
    </main>
  );
}
