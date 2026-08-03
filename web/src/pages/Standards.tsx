import { useEffect, useState } from "react";
import { api } from "../api/client";

export function Standards() {
  const [items, setItems] = useState<Array<Record<string, unknown>>>([]);

  useEffect(() => {
    api.standards().then((page) => setItems(page.items)).catch(() => undefined);
  }, []);

  return (
    <main>
      <h1>标准</h1>
      <ul>
        {items.slice(0, 50).map((rule) => (
          <li key={String(rule.rule_id ?? rule.ruleId ?? "unknown")}>
            {String(rule.title ?? rule.rule_id ?? "")}
          </li>
        ))}
      </ul>
    </main>
  );
}
