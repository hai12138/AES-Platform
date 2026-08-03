"""Report renderers for S12 (Terminal/JSON/Markdown/HTML)."""

from __future__ import annotations

import html
import json
from typing import Any


def render_json(data: Any) -> str:
    return json.dumps(data, ensure_ascii=False, indent=2, default=str)


def render_markdown(report: dict[str, Any]) -> str:
    lines = [f"# {report.get('title', 'AES S12 Report')}"]
    for section, payload in report.get("sections", {}).items():
        lines.append(f"\n## {section}\n")
        lines.append("```json")
        lines.append(json.dumps(payload, ensure_ascii=False, indent=2, default=str))
        lines.append("```")
    return "\n".join(lines)


def render_html(report: dict[str, Any]) -> str:
    title = html.escape(report.get("title", "AES S12 Report"))
    body = []
    for section, payload in report.get("sections", {}).items():
        body.append(f"<h2>{html.escape(section)}</h2>")
        body.append(
            "<pre>" + html.escape(json.dumps(payload, ensure_ascii=False, indent=2, default=str)) + "</pre>"
        )
    return (
        "<!DOCTYPE html><html><head><meta charset='utf-8'>"
        f"<title>{title}</title></head><body><h1>{title}</h1>"
        + "\n".join(body)
        + "</body></html>"
    )


def render_terminal(report: dict[str, Any]) -> str:
    lines = [report.get("title", "AES S12 Report")]
    for section, payload in report.get("sections", {}).items():
        lines.append(f"\n== {section} ==")
        lines.append(json.dumps(payload, ensure_ascii=False, indent=2, default=str))
    return "\n".join(lines)
