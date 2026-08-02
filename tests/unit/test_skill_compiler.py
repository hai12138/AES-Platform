"""S10 canonical skill compiler and linter tests."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from aes_skills.compiler import SkillCompiler, SkillLinter
from aes_skills.errors import SkillValidationError
from aes_skills.model.enums import SkillStatus
from aes_skills.source import load_skill_source
from aes_workflows.service import _definition_from_dict
from aes_workflows.workflow import load_workflow
from tests.fixtures.skills_helpers import SKILL_ROOT, WORKFLOW_ROOT


def test_compile_produces_canonical_artifact(tmp_path: Path) -> None:
    source = load_skill_source(SKILL_ROOT / "aes-audit-agent-project.yaml")
    workflow = load_workflow(WORKFLOW_ROOT / "aes-audit-agent-project.yaml")
    compiler = SkillCompiler(output_root=tmp_path)
    artifact = compiler.compile(source, workflow, source_root=SKILL_ROOT)
    assert "SKILL.md" in artifact.files
    assert "skill-manifest.yaml" in artifact.files
    assert "checksums.json" in artifact.files
    output = tmp_path / "aes-audit-agent-project"
    assert (output / "SKILL.md").exists()
    assert (output / "references" / "rule-index.md").exists()
    assert (output / "references").is_dir()
    assert (output / "scripts").is_dir()
    assert (output / "assets").is_dir()
    # Deterministic: rebuilding yields the same artifact hash.
    second = compiler.compile(source, workflow, source_root=SKILL_ROOT)
    assert artifact.artifact_hash == second.artifact_hash
    assert artifact.files == second.files


def test_compile_requires_accepted_workflow(tmp_path: Path) -> None:
    from dataclasses import replace

    from aes_workflows.model.enums import WorkflowStatus

    source = load_skill_source(SKILL_ROOT / "aes-audit-agent-project.yaml")
    workflow = load_workflow(WORKFLOW_ROOT / "aes-audit-agent-project.yaml")
    workflow = replace(workflow, status=WorkflowStatus.DRAFT)
    compiler = SkillCompiler(output_root=tmp_path)
    with pytest.raises(SkillValidationError):
        compiler.compile(source, workflow, source_root=SKILL_ROOT)


def test_compile_requires_ready_source(tmp_path: Path) -> None:
    from dataclasses import replace

    from aes_skills.model.enums import SkillStatus

    source = load_skill_source(SKILL_ROOT / "aes-audit-agent-project.yaml")
    source = replace(source, status=SkillStatus.DRAFT)
    workflow = load_workflow(WORKFLOW_ROOT / "aes-audit-agent-project.yaml")
    compiler = SkillCompiler(output_root=tmp_path)
    with pytest.raises(SkillValidationError):
        compiler.compile(source, workflow, source_root=SKILL_ROOT)


def test_linter_blocks_broken_reference(tmp_path: Path) -> None:
    from dataclasses import replace

    source = load_skill_source(SKILL_ROOT / "aes-audit-agent-project.yaml")
    source = replace(source, references=["does-not-exist.md"])
    workflow = load_workflow(WORKFLOW_ROOT / "aes-audit-agent-project.yaml")
    findings = SkillLinter().lint(source, workflow, source_root=SKILL_ROOT)
    assert any(item["code"] == "BROKEN_REFERENCE" for item in findings)
    assert SkillLinter().has_errors(findings) is True


def test_linter_rejects_shell_true_script(tmp_path: Path) -> None:
    from dataclasses import replace

    script_dir = tmp_path / "scripts"
    script_dir.mkdir(parents=True)
    (script_dir / "run.py").write_text("import subprocess\nsubprocess.run(cmd, shell=True)\n", encoding="utf-8")
    source = load_skill_source(SKILL_ROOT / "aes-audit-agent-project.yaml")
    source = replace(source, scripts=["run.py"])
    workflow = load_workflow(WORKFLOW_ROOT / "aes-audit-agent-project.yaml")
    findings = SkillLinter().lint(source, workflow, source_root=tmp_path)
    assert any(item["code"] == "UNSAFE_SCRIPT" for item in findings)


def test_skill_source_no_absolute_paths_or_secrets() -> None:
    import re

    for path in SKILL_ROOT.glob("*.yaml"):
        text = path.read_text(encoding="utf-8")
        assert "C:\\" not in text and "D:\\" not in text
        assert not re.search(r"sk-[A-Za-z0-9]{16,}", text)
        assert "api_key=" not in text


def test_checksums_verify_after_build(tmp_path: Path) -> None:
    source = load_skill_source(SKILL_ROOT / "aes-init-agent-project.yaml")
    workflow = load_workflow(WORKFLOW_ROOT / "aes-init-agent-project.yaml")
    compiler = SkillCompiler(output_root=tmp_path)
    artifact = compiler.compile(source, workflow, source_root=SKILL_ROOT)
    findings = SkillLinter().lint(
        source, workflow, source_root=SKILL_ROOT,
        artifact=artifact, artifact_root=tmp_path / "aes-init-agent-project",
    )
    assert not SkillLinter().has_errors(findings)
