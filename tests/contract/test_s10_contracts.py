"""S10 public contract tests: enums, IDs, workflow structure."""

from __future__ import annotations

import re
from pathlib import Path

from aes_workflows.capability import CapabilityRegistry
from aes_workflows.model.enums import CapabilityId, StepType, WorkflowStatus
from aes_skills.model.enums import SkillStatus


def test_workflow_status_contract() -> None:
    assert [item.value for item in WorkflowStatus] == [
        "DRAFT", "REVIEW_REQUIRED", "ACCEPTED", "DEPRECATED", "SUPERSEDED",
        "ARCHIVED",
    ]


def test_step_types_contract() -> None:
    assert {item.value for item in StepType} == {
        "INSTRUCTION", "AES_CLI_COMMAND", "KNOWLEDGE_QUERY", "STANDARD_QUERY",
        "PROJECT_INSPECTION", "STATIC_VALIDATION", "RUNTIME_EVALUATION",
        "ASSURANCE_CHECK", "USER_INPUT", "USER_APPROVAL", "CONDITIONAL",
        "BOUNDED_LOOP", "PARALLEL_GROUP", "ARTIFACT_READ", "ARTIFACT_WRITE",
        "REPORT_GENERATION", "GIT_OPERATION", "COMPLETION_GATE", "ROLLBACK",
        "MANUAL_ACTION",
    }


def test_capability_ids_contract() -> None:
    assert {item.value for item in CapabilityId} == {
        "READ_FILES", "WRITE_FILES", "SEARCH_FILES", "RUN_SAFE_COMMAND",
        "RUN_TESTS", "GIT_READ", "GIT_WRITE", "USER_APPROVAL", "AES_CLI",
        "AES_KNOWLEDGE_QUERY", "AES_STANDARD_QUERY", "AES_PROJECT_INSPECT",
        "AES_STATIC_VALIDATE", "AES_RUNTIME_EVALUATE", "AES_ASSURANCE_REPORT",
        "STRUCTURED_OUTPUT", "PARALLEL_EXECUTION", "ISOLATED_WORKTREE",
        "CONTEXT_LOADING",
    }


def test_skill_status_contract() -> None:
    assert [item.value for item in SkillStatus] == [
        "DRAFT", "REVIEW_REQUIRED", "READY", "DEPRECATED", "SUPERSEDED",
    ]


def test_workflow_id_format() -> None:
    pattern = re.compile(r"^WF-AES-[A-Z-]+$")
    assert pattern.match("WF-AES-INIT-PROJECT")
    assert not pattern.match("wf-aes-init")


def test_frozen_schemas_unchanged(repo_root: Path) -> None:
    assert len(list((repo_root / "schemas").glob("*.schema.yaml"))) == 21
    assert (repo_root / "registry" / "architecture" / "module-dependencies.yaml").exists()
    assert (repo_root / "skills").is_dir()
    assert (repo_root / "workflows").is_dir()
