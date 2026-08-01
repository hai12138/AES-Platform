"""MILESTONES.md must define S0-S13 with deliverables, acceptance criteria and no-MVP constraints."""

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


def _sections(text: str) -> dict[str, str]:
    sections: dict[str, str] = {}
    current: str | None = None
    body: list[str] = []
    for line in text.splitlines():
        match = STAGE_HEADING_RE.match(line)
        if match:
            if current:
                sections[current] = "\n".join(body)
            current = match.group(1)
            body = []
        elif current:
            body.append(line)
    if current:
        sections[current] = "\n".join(body)
    return sections


def test_all_stages_present_in_order(repo_root: Path) -> None:
    text = (repo_root / "MILESTONES.md").read_text(encoding="utf-8")
    sections = _sections(text)
    assert list(sections) == EXPECTED_STAGES


def test_every_stage_has_deliverables_acceptance_and_no_mvp(repo_root: Path) -> None:
    text = (repo_root / "MILESTONES.md").read_text(encoding="utf-8")
    sections = _sections(text)
    for stage in EXPECTED_STAGES:
        body = sections[stage]
        for marker in ("### 交付", "### 验收标准", "### 约束"):
            assert marker in body, f"{stage} missing '{marker}'"
        assert any(marker in body for marker in NO_MVP_MARKERS), f"{stage} missing no-MVP constraint"


def test_s0_contains_all_acceptance_commands(repo_root: Path) -> None:
    text = (repo_root / "MILESTONES.md").read_text(encoding="utf-8")
    s0 = _sections(text)["S0"]
    for command in S0_COMMANDS:
        assert command in s0, f"S0 missing acceptance command '{command}'"
