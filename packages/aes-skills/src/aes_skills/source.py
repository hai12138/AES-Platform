"""Canonical Skill Source: YAML loading and validation."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

from aes_skills.errors import skill_invalid
from aes_skills.model.enums import SkillStatus
from aes_skills.model.types import SkillSource
from aes_skills.util import stable_hash
from aes_workflows.util import normalize_text


def skill_content_hash(source: SkillSource) -> str:
    payload = "\x1f".join(
        [
            source.skill_id,
            source.version,
            normalize_text(source.name),
            normalize_text(source.description),
            source.workflow_id,
            source.workflow_version,
            "\x1e".join(sorted(source.required_capabilities)),
            "\x1e".join(sorted(source.standard_dependencies)),
            "\x1e".join(sorted(source.knowledge_dependencies)),
            "\x1e".join(sorted(source.scripts)),
            "\x1e".join(sorted(source.references)),
            "\x1e".join(sorted(source.assets)),
            str(source.context_budget),
        ]
    )
    return stable_hash(payload, length=64)


def load_skill_source(path: Path) -> SkillSource:
    data = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise skill_invalid("skill source must be a mapping")
    skill_id = str(data.get("skill_id", ""))
    if not skill_id:
        raise skill_invalid("skill_id is required")
    name = str(data.get("name", ""))
    if not name:
        raise skill_invalid(f"skill {skill_id}: name is required")
    description = str(data.get("description", ""))
    if not description:
        raise skill_invalid(f"skill {skill_id}: description is required")
    try:
        status = SkillStatus(str(data.get("status", "DRAFT")).upper())
    except ValueError:
        status = SkillStatus.DRAFT
    source = SkillSource(
        skill_id=skill_id,
        version=str(data.get("version", "1.0.0")),
        name=name,
        title=str(data.get("title", "")),
        description=description,
        status=status,
        workflow_id=str(data.get("workflow_id", "")),
        workflow_version=str(data.get("workflow_version", "")),
        trigger_policy=data.get("trigger_policy", {}) or {},
        invocation_policy=data.get("invocation_policy", {}) or {},
        required_capabilities=list(data.get("required_capabilities", []) or []),
        optional_capabilities=list(data.get("optional_capabilities", []) or []),
        inputs=list(data.get("inputs", []) or []),
        outputs=list(data.get("outputs", []) or []),
        standard_dependencies=list(data.get("standard_dependencies", []) or []),
        knowledge_dependencies=list(data.get("knowledge_dependencies", []) or []),
        scripts=list(data.get("scripts", []) or []),
        references=list(data.get("references", []) or []),
        assets=list(data.get("assets", []) or []),
        security_policy=data.get("security_policy", {}) or {},
        context_budget=int(data.get("context_budget", 8000) or 8000),
        compatibility=data.get("compatibility", {}) or {},
        maintainer=str(data.get("maintainer", "aes")),
    )
    object.__setattr__(source, "content_hash", skill_content_hash(source))
    return source


def load_skill_sources(root: Path) -> list[SkillSource]:
    sources: list[SkillSource] = []
    for path in sorted(Path(root).glob("*.yaml")):
        try:
            sources.append(load_skill_source(path))
        except Exception:
            continue
    return sources
