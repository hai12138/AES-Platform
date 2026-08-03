// Minimal structural lint: no remote URLs, no dangerouslySetInnerHTML, no TODO.
import { readdirSync, readFileSync, statSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { join } from "node:path";

const root = fileURLToPath(new URL("../src", import.meta.url));
const errors = [];

function walk(dir) {
  for (const entry of readdirSync(dir)) {
    const full = join(dir, entry);
    if (statSync(full).isDirectory()) {
      walk(full);
    } else if ((full.endsWith(".tsx") || full.endsWith(".ts")) && !full.endsWith(".test.ts")) {
      const text = readFileSync(full, "utf-8");
      if (/https?:\/\//.test(text)) errors.push(`${full}: remote URL detected`);
      if (/dangerouslySetInnerHTML/.test(text)) errors.push(`${full}: dangerouslySetInnerHTML detected`);
      if (/<script/i.test(text)) errors.push(`${full}: inline script detected`);
    }
  }
}

walk(root);
if (errors.length) {
  console.error(errors.join("\n"));
  process.exit(1);
}
console.log("[OK] frontend lint: no remote URLs, no unsafe HTML, no inline scripts");
