"""Stage milestone validation."""

from __future__ import annotations

import re
from pathlib import Path

STAGE_HEADING_RE = re.compile(r"^##\s+(S\d+)\s+(.+)$")
EXPECTED_STAGES = [f"S{i}" for i in range(14)]
NO_MVP_MARKERS = ("不缩减为 MVP", "不开发 MVP", "不降级为 MVP")
S0_COMMANDS = [
    "uv sync",
    "uv run pytest tests/contract",
    "uv run aes-dev validate-schemas",
    "uv run aes-dev validate-doc-links",
    "uv run aes-dev validate-architecture",
    "uv run aes-dev validate-milestones",
    "uv run aes-dev validate-traceability-model",
]


def _split_sections(text: str) -> list[tuple[str, str]]:
    sections: list[tuple[str, str]] = []
    current: tuple[str, str] | None = None
    body: list[str] = []
    for line in text.splitlines():
        match = STAGE_HEADING_RE.match(line)
        if match:
            if current:
                sections.append((current[0], "\n".join(body)))
            current = (match.group(1), match.group(2))
            body = []
        elif current:
            body.append(line)
    if current:
        sections.append((current[0], "\n".join(body)))
    return sections


def validate_milestones(root: Path) -> list[str]:
    """Return a list of milestone validation errors (empty when the stage plan is complete)."""
    errors: list[str] = []
    path = root / "MILESTONES.md"
    if not path.exists():
        return ["MILESTONES.md is missing"]
    text = path.read_text(encoding="utf-8")
    sections = _split_sections(text)
    present = [stage for stage, _ in sections]
    if present != EXPECTED_STAGES:
        errors.append(f"stage order mismatch: expected {EXPECTED_STAGES}, got {present}")

    section_map = dict(sections)
    for stage in EXPECTED_STAGES:
        body = section_map.get(stage, "")
        if not body:
            errors.append(f"{stage}: section missing")
            continue
        for marker in ("### 交付", "### 验收标准", "### 约束"):
            if marker not in body:
                errors.append(f"{stage}: missing subsection '{marker}'")
        if not any(marker in body for marker in NO_MVP_MARKERS):
            errors.append(f"{stage}: missing explicit no-MVP constraint")

    s0_body = section_map.get("S0", "")
    for command in S0_COMMANDS:
        if command not in s0_body:
            errors.append(f"S0: missing acceptance command '{command}'")
    return errors
