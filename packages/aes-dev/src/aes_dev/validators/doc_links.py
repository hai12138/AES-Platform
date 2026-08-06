"""Markdown relative link validation."""

from __future__ import annotations

import re
from pathlib import Path

LINK_RE = re.compile(r"\[[^\]]*\]\(([^)]+)\)")
SKIP_PREFIXES = ("http://", "https://", "mailto:", "aes://", "urn:", "#", "<http", "<https")


def validate_doc_links(root: Path) -> list[str]:
    """Return a list of broken relative links found in repository Markdown files."""
    errors: list[str] = []
    md_files = sorted(
        path
        for path in root.rglob("*.md")
        if ".git" not in path.parts
        and ".venv" not in path.parts
        and "node_modules" not in path.parts
        and "__pycache__" not in path.parts
        and "dist" not in path.parts
        and "build" not in path.parts
        and ".tools" not in path.parts
        # dev scratch dirs (acceptance fixtures) never contain real doc links
        and not any(
            part.startswith((".pytest-tmp", ".reliable-gp", ".acceptance-", ".execution-"))
            for part in path.parts
        )
    )
    for path in md_files:
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            errors.append(f"{path}: unreadable ({exc})")
            continue
        for match in LINK_RE.finditer(text):
            target = match.group(1).strip()
            if target.startswith("<") and target.endswith(">"):
                target = target[1:-1]
            if any(target.lower().startswith(prefix) for prefix in SKIP_PREFIXES):
                continue
            if "#" in target:
                target, _anchor = target.split("#", 1)
            if not target:
                continue
            resolved = (path.parent / target).resolve()
            if not resolved.exists():
                errors.append(f"{path}: broken link -> {match.group(1)}")
    return errors
