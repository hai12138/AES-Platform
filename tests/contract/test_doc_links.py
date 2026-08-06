"""Every relative Markdown link must resolve to an existing file."""

from __future__ import annotations

import re
from pathlib import Path

LINK_RE = re.compile(r"\[[^\]]*\]\(([^)]+)\)")
SKIP_PREFIXES = ("http://", "https://", "mailto:", "aes://", "urn:", "#", "<http", "<https")


def _broken_links(root: Path) -> list[tuple[Path, str]]:
    broken: list[tuple[Path, str]] = []
    for path in sorted(root.rglob("*.md")):
        if (
            ".git" in path.parts
            or ".venv" in path.parts
            or "node_modules" in path.parts
            or "__pycache__" in path.parts
            or "dist" in path.parts
            or "build" in path.parts
            or ".tools" in path.parts
            or any(part.startswith(".pytest-tmp") or part.startswith(".reliable-gp")
                   or part.startswith(".acceptance-") or part.startswith(".execution-")
                   for part in path.parts)
        ):
            continue
        text = path.read_text(encoding="utf-8")
        for match in LINK_RE.finditer(text):
            target = match.group(1).strip()
            if target.startswith("<") and target.endswith(">"):
                target = target[1:-1]
            if any(target.lower().startswith(prefix) for prefix in SKIP_PREFIXES):
                continue
            if "#" in target:
                target, _ = target.split("#", 1)
            if not target:
                continue
            if not (path.parent / target).resolve().exists():
                broken.append((path, match.group(1)))
    return broken


def test_all_relative_links_resolve(repo_root: Path) -> None:
    broken = _broken_links(repo_root)
    assert not broken, f"broken links: {[(str(p), t) for p, t in broken[:10]]}"
