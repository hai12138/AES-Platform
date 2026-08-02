"""Canonical Skill Compiler: deterministic SKILL.md + manifest + checksums."""

from __future__ import annotations

import json
import os
import shutil
import stat
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from aes_skills.errors import skill_invalid
from aes_skills.model.enums import SkillStatus
from aes_skills.model.types import SkillArtifact, SkillSource
from aes_skills.util import canonical_json, content_hash, file_hash, stable_hash
from aes_skills.version import COMPILER_VERSION, TEMPLATE_VERSION
from aes_workflows.model.enums import WorkflowStatus
from aes_workflows.model.types import WorkflowDefinition


def _utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


class SkillCompiler:
    """Deterministic build; build time never enters content hashes."""

    def __init__(self, *, output_root: str | Path) -> None:
        self.output_root = Path(output_root)

    def compile(
        self,
        source: SkillSource,
        workflow: WorkflowDefinition,
        *,
        source_root: Path,
        full_rebuild: bool = False,
        previous_artifact: SkillArtifact | None = None,
    ) -> SkillArtifact:
        if workflow.status != WorkflowStatus.ACCEPTED:
            raise skill_invalid(
                f"workflow {workflow.workflow_id} status {workflow.status.value} "
                "is not ACCEPTED; cannot compile skill"
            )
        if source.status != SkillStatus.READY:
            raise skill_invalid(f"skill {source.skill_id} is not READY")
        output_dir = self.output_root / _safe_dirname(source.name)
        for subdir in ("references", "scripts", "assets"):
            (output_dir / subdir).mkdir(parents=True, exist_ok=True)
        previous_files = previous_artifact.files if previous_artifact else {}
        files: dict[str, str] = {}

        skill_md = self._render_skill_md(source, workflow)
        files["SKILL.md"] = self._write(
            output_dir / "SKILL.md", skill_md, previous_files, full_rebuild
        )
        manifest_file = output_dir / "skill-manifest.yaml"
        for kind, rels in (
            ("references", source.references),
            ("scripts", source.scripts),
            ("assets", source.assets),
        ):
            for rel in rels:
                target = output_dir / kind / rel
                source_file = source_root / kind / rel
                if not source_file.is_file():
                    raise skill_invalid(
                        f"skill {source.skill_id}: missing {kind}/{rel}"
                    )
                target.parent.mkdir(parents=True, exist_ok=True)
                if full_rebuild or _needs_copy(source_file, target, previous_files, kind, rel):
                    shutil.copy2(source_file, target)
                    _make_writable(target)
                files[f"{kind}/{rel}"] = file_hash(target)

        manifest = self._build_manifest(source, workflow)
        manifest_yaml = _dict_to_yaml(manifest)
        files["skill-manifest.yaml"] = self._write(
            manifest_file, manifest_yaml, previous_files, full_rebuild
        )
        # Artifact hash excludes skill-manifest.yaml so the manifest can record
        # its own artifact hash without a circular dependency.
        artifact_hash = stable_hash(
            source.skill_id, source.version,
            canonical_json(
                {
                    rel: digest
                    for rel, digest in sorted(files.items())
                    if rel != "skill-manifest.yaml"
                }
            ),
            length=64,
        )
        build_id = "BLD-" + stable_hash(
            source.skill_id, source.version, artifact_hash, length=16,
        ).upper()
        manifest["artifact_hash"] = artifact_hash
        manifest["build_id"] = build_id
        files["skill-manifest.yaml"] = self._write(
            manifest_file, _dict_to_yaml(manifest), {}, True
        )
        checksums = {"files": dict(sorted(files.items()))}
        checksum_text = canonical_json(checksums) + "\n"
        files["checksums.json"] = self._write(
            output_dir / "checksums.json", checksum_text, previous_files, full_rebuild
        )
        artifact_hash = stable_hash(
            source.skill_id, source.version,
            canonical_json(
                {
                    rel: digest
                    for rel, digest in sorted(files.items())
                    if rel != "skill-manifest.yaml"
                }
            ),
            length=64,
        )
        return SkillArtifact(
            skill_id=source.skill_id,
            version=source.version,
            artifact_hash=artifact_hash,
            build_id=build_id,
            files=files,
            manifest=manifest,
            built_at=_utcnow(),
        )

    def _write(
        self,
        path: Path,
        content: str,
        previous_files: dict[str, str],
        full_rebuild: bool,
    ) -> str:
        digest = content_hash(content)
        rel = path.relative_to(self.output_root).as_posix()
        if not full_rebuild and previous_files.get(rel) == digest and path.exists():
            return digest
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8", newline="\n")
        return digest

    def _render_skill_md(
        self, source: SkillSource, workflow: WorkflowDefinition
    ) -> str:
        lines = [
            "---",
            f"name: {_yaml_scalar(source.name)}",
            f"description: {_yaml_scalar(source.description)}",
            "---",
            "",
            f"# {source.title or source.name}",
            "",
            "## Purpose",
            "",
            source.description,
            "",
            "## When to use",
            "",
        ]
        lines.extend(f"- {item}" for item in (workflow.positive_trigger_examples or ["相关任务"]))
        lines.append("")
        lines.append("## When not to use")
        lines.append("")
        lines.extend(
            f"- {item}" for item in (workflow.negative_trigger_examples or ["不相关任务"])
        )
        lines.append("")
        lines.append("## Required inputs")
        lines.append("")
        lines.extend(f"- {item}" for item in (source.inputs or ["project path"]))
        lines.append("")
        lines.append("## Preconditions")
        lines.append("")
        lines.extend(f"- {item}" for item in (workflow.preconditions or ["项目可读"]))
        lines.append("")
        lines.append("## Workflow")
        lines.append("")
        for step in workflow.steps:
            prefix = {
                "USER_APPROVAL": "1. [APPROVAL]",
                "COMPLETION_GATE": "1. [GATE]",
                "MANUAL_ACTION": "1. [MANUAL]",
                "BOUNDED_LOOP": "1. [LOOP]",
            }.get(step.step_type.value, "1.")
            lines.append(f"{prefix} {step.title}")
            if step.approval_required:
                lines[-1] += "（需用户批准）"
        lines.append("")
        lines.append("## Safety boundaries")
        lines.append("")
        lines.extend(
            f"- {key}: {value}"
            for key, value in (source.security_policy or {}).items()
        )
        lines.append("")
        lines.append("## Completion gates")
        lines.append("")
        for gate in workflow.completion_gates:
            if isinstance(gate, dict):
                lines.append(f"- {gate.get('gate_id', '')}: {gate.get('description', '')}")
            else:
                lines.append(f"- {gate}")
        lines.append("")
        lines.append("## Failure handling")
        lines.append("")
        lines.append(f"- failure_policy: {workflow.failure_policy}")
        if workflow.rollback_policy:
            lines.append("- rollback: " + "; ".join(workflow.rollback_policy))
        lines.append("")
        lines.append("## Evidence requirements")
        lines.append("")
        lines.extend(
            f"- {item}" for item in (workflow.evidence_requirements or ["保留证据"])
        )
        lines.append("")
        lines.append("## References")
        lines.append("")
        if source.references:
            lines.extend(f"- references/{item}" for item in source.references)
        lines.append("")
        return "\n".join(lines)

    def _build_manifest(
        self, source: SkillSource, workflow: WorkflowDefinition
    ) -> dict[str, Any]:
        return {
            "skill_id": source.skill_id,
            "skill_version": source.version,
            "name": source.name,
            "description": source.description,
            "workflow_id": workflow.workflow_id,
            "workflow_version": workflow.version,
            "compiler_id": "aes-skill-compiler",
            "compiler_version": COMPILER_VERSION,
            "template_version": TEMPLATE_VERSION,
            "source_hash": source.content_hash,
            "artifact_hash": "",
            "build_id": "",
            "required_capabilities": source.required_capabilities,
            "optional_capabilities": source.optional_capabilities,
            "standard_release": "",
            "standard_snapshot": "",
            "rule_versions": {
                rule: "1.0.0" for rule in source.standard_dependencies
            },
            "knowledge_snapshot": "",
            "evaluation_dataset_versions": {},
            "scripts": source.scripts,
            "references": source.references,
            "assets": source.assets,
            "compatibility": source.compatibility,
            "build_time": "",  # never used for hashing
        }


def _needs_copy(
    source_file: Path,
    target: Path,
    previous_files: dict[str, str],
    kind: str,
    rel: str,
) -> bool:
    current = file_hash(source_file)
    rel_path = f"{kind}/{rel}"
    return not target.exists() or previous_files.get(rel_path) != current


def _make_writable(path: Path) -> None:
    """copy2 preserves the source mode; clear read-only so artifacts rebuild."""
    try:
        current = path.stat().st_mode
        path.chmod(current | stat.S_IWUSR)
    except OSError:
        try:
            os.chmod(path, stat.S_IWRITE | stat.S_IREAD)
        except OSError:
            pass


def _safe_dirname(name: str) -> str:
    safe = "".join(ch for ch in name if ch.isalnum() or ch in "-_.").strip(".")
    return safe or "skill"


def _yaml_scalar(value: str) -> str:
    if any(ch in value for ch in ":{}[]#&*!|>'\"%@`"):
        return '"' + value.replace('"', '\\"') + '"'
    return value


def _dict_to_yaml(data: dict[str, Any]) -> str:
    import yaml

    return yaml.safe_dump(data, allow_unicode=True, sort_keys=False)


class SkillLinter:
    """Static checks; ERROR entries block publication."""

    def lint(
        self,
        source: SkillSource,
        workflow: WorkflowDefinition | None,
        *,
        source_root: Path,
        artifact: SkillArtifact | None = None,
        artifact_root: Path | None = None,
    ) -> list[dict[str, str]]:
        findings: list[dict[str, str]] = []

        def error(code: str, message: str) -> None:
            findings.append({"level": "ERROR", "code": code, "message": message})

        def warn(code: str, message: str) -> None:
            findings.append({"level": "WARNING", "code": code, "message": message})

        if not source.name or len(source.name) < 2:
            error("MISSING_NAME", "skill name is missing or too short")
        if not source.description:
            error("MISSING_DESCRIPTION", "skill description is missing")
        elif len(source.description) > 600:
            warn("DESCRIPTION_TOO_WIDE", "description may be too broad")
        if not source.trigger_policy.get("positive_intents"):
            error("MISSING_TRIGGER", "trigger_policy.positive_intents missing")
        if not source.trigger_policy.get("negative_intents"):
            warn("MISSING_NEGATIVE_BOUNDARY", "no negative intents declared")
        if workflow is None:
            error("MISSING_WORKFLOW", "workflow binding missing")
        elif workflow.status != WorkflowStatus.ACCEPTED:
            error("WORKFLOW_NOT_ACCEPTED", "bound workflow is not ACCEPTED")
        if not workflow or not workflow.completion_gates:
            error("MISSING_COMPLETION_GATE", "no completion gates declared")
        if not workflow or not workflow.failure_policy:
            error("MISSING_FAILURE_POLICY", "no failure policy declared")
        if not source.security_policy:
            warn("MISSING_SECURITY_BOUNDARY", "no security policy declared")
        for rel in source.references:
            if not (source_root / "references" / rel).is_file():
                error("BROKEN_REFERENCE", f"missing reference {rel}")
        for rel in source.scripts:
            script = source_root / "scripts" / rel
            if not script.is_file():
                error("BROKEN_SCRIPT", f"missing script {rel}")
            elif "shell=True" in script.read_text(encoding="utf-8", errors="replace"):
                error("UNSAFE_SCRIPT", f"script {rel} uses shell=True")
        for rel in source.assets:
            if not (source_root / "assets" / rel).is_file():
                error("BROKEN_ASSET", f"missing asset {rel}")
        if artifact is not None:
            if artifact_root is None:
                error("MISSING_CHECKSUMS", "artifact missing checksums.json")
            else:
                checksums_path = artifact_root / "checksums.json"
                if not checksums_path.exists():
                    error("MISSING_CHECKSUMS", "artifact missing checksums.json")
                else:
                    try:
                        checksums = json.loads(checksums_path.read_text(encoding="utf-8"))
                        for rel, digest in (checksums.get("files") or {}).items():
                            target = artifact_root / rel
                            if not target.exists() or file_hash(target) != digest:
                                error("HASH_MISMATCH", f"hash mismatch for {rel}")
                    except json.JSONDecodeError:
                        error("INVALID_CHECKSUMS", "checksums.json is invalid")
        return findings

    def has_errors(self, findings: list[dict[str, str]]) -> bool:
        return any(finding["level"] == "ERROR" for finding in findings)
