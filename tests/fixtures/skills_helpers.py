"""Shared S10 workflow/skill test helpers."""

from __future__ import annotations

import tempfile
from pathlib import Path
from typing import Any

from aes_skills.service import SkillService
from aes_skills.storage.repository import SkillRepository
from aes_workflows.service import WorkflowService
from aes_workflows.storage.repository import WorkflowRepository
from aes_storage.engine import StorageHandle
from tests.fixtures.project_helpers import build_audit_harness


REPO_ROOT = Path(__file__).resolve().parents[2]
WORKFLOW_ROOT = REPO_ROOT / "registry" / "workflows"
SKILL_ROOT = REPO_ROOT / "skills"


def build_skills_harness(
    tmp_path: Path,
    *,
    home: Path | None = None,
) -> dict[str, Any]:
    """Full S10 harness: standards + workflows + skills."""
    audit_harness = build_audit_harness(tmp_path, home=home)
    handle: StorageHandle = audit_harness["handle"]
    workflow_service = WorkflowService(WorkflowRepository(handle))
    workflow_service.register_from_directory(WORKFLOW_ROOT)
    output_root = Path(tempfile.mkdtemp(prefix="aes-skills-out-"))
    skill_service = SkillService(
        SkillRepository(handle),
        workflow_service,
        output_root=output_root,
        source_root=SKILL_ROOT,
    )
    skill_service.register_from_directory()
    return {
        **audit_harness,
        "workflow_service": workflow_service,
        "workflow_repository": WorkflowRepository(handle),
        "skill_service": skill_service,
        "skill_repository": SkillRepository(handle),
        "workflow_root": WORKFLOW_ROOT,
        "skill_root": SKILL_ROOT,
    }


def build_all_skills(harness: dict[str, Any]) -> dict[str, Any]:
    """Build every registered skill; returns results keyed by skill id."""
    results: dict[str, Any] = {}
    for item in harness["skill_service"].list():
        results[item["skill_id"]] = harness["skill_service"].build(
            item["skill_id"], full_rebuild=True
        )
    return results
