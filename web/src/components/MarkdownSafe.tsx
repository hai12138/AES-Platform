/* Safe text rendering: no HTML, no Markdown execution (S13 §8). */
export function MarkdownSafe({ text }: { text: string }) {
  return <pre style={{ whiteSpace: "pre-wrap" }}>{text}</pre>;
}

export function escapeHtml(text: string): string {
  return text
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}
