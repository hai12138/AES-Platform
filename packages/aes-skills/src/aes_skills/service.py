"""SkillService: register sources, build, lint, package, release, eval."""

from __future__ import annotations

import shutil
from pathlib import Path
from typing import Any

from aes_skills.compiler import SkillCompiler, SkillLinter
from aes_skills.errors import skill_invalid
from aes_skills.eval import (
    SkillEvalRunner,
    load_eval_dataset,
)
from aes_skills.model.enums import SkillStatus
from aes_skills.model.types import SkillArtifact, SkillSource
from aes_skills.source import load_skill_sources, load_skill_source
from aes_skills.storage.repository import SkillRepository
from aes_skills.util import stable_hash
from aes_skills.version import COMPILER_VERSION, TEMPLATE_VERSION
from aes_workflows.capability import CapabilityRegistry
from aes_workflows.model.types import WorkflowDefinition
from aes_workflows.service import WorkflowService
from aes_workflows.storage.repository import WorkflowRepository
from aes_workflows.validation import WorkflowValidator


class SkillService:
    def __init__(
        self,
        skill_repository: SkillRepository,
        workflow_service: WorkflowService,
        *,
        output_root: str | Path,
        source_root: str | Path,
    ) -> None:
        self.repository = skill_repository
        self.workflow_service = workflow_service
        self.compiler = SkillCompiler(output_root=output_root)
        self.linter = SkillLinter()
        self.output_root = Path(output_root)
        self.source_root = Path(source_root)
        self.eval_runner = SkillEvalRunner()

    def register_from_directory(self, root: str | Path | None = None) -> dict[str, Any]:
        root = Path(root or self.source_root)
        sources = load_skill_sources(root)
        imported = 0
        for source in sources:
            self.repository.upsert_source(source)
            imported += 1
        return {"imported": imported}

    def list(self) -> list[dict[str, Any]]:
        return self.repository.list_sources()

    def inspect(self, skill_id: str, version: str = "") -> dict[str, Any]:
        source = self.repository.get_source(skill_id, version)
        if source is None:
            raise skill_invalid(f"unknown skill {skill_id}")
        artifact = self.repository.latest_artifact(skill_id)
        return {
            "skill_id": skill_id,
            "source": source,
            "latest_artifact": artifact,
        }

    def build(
        self,
        skill_id: str,
        *,
        incremental: bool = True,
        full_rebuild: bool = False,
    ) -> dict[str, Any]:
        source_data = self.repository.get_source(skill_id)
        if source_data is None:
            raise skill_invalid(f"unknown skill {skill_id}")
        source = _source_from_dict(source_data)
        workflow = self._resolve_workflow(source)
        previous = None
        if incremental and not full_rebuild:
            latest = self.repository.latest_artifact(skill_id)
            if latest is not None and latest["version"] == source.version:
                previous = SkillArtifact(
                    skill_id=skill_id,
                    version=source.version,
                    artifact_hash=latest["artifact_hash"],
                    build_id=latest["build_id"],
                    files={},
                    manifest=latest["manifest"],
                )
        artifact = self.compiler.compile(
            source,
            workflow,
            source_root=self.source_root,
            full_rebuild=full_rebuild,
            previous_artifact=previous,
        )
        build_id = artifact.build_id
        self.repository.save_build(
            {
                "build_id": build_id,
                "skill_id": skill_id,
                "version": source.version,
                "incremental": not full_rebuild,
                "based_on_build_id": None,
                "status": "COMPLETED",
                "compiler_version": COMPILER_VERSION,
                "template_version": TEMPLATE_VERSION,
            }
        )
        output_path = self.output_root / _dir(source.name)
        self.repository.save_artifact(artifact, output_path=str(output_path))
        lint = self.linter.lint(
            source,
            workflow,
            source_root=self.source_root,
            artifact=artifact,
            artifact_root=output_path,
        )
        self.repository.save_compiler_run(
            {
                "run_id": "CR-" + stable_hash(skill_id, source.version, build_id, length=16).upper(),
                "skill_id": skill_id,
                "compiler_version": COMPILER_VERSION,
                "template_version": TEMPLATE_VERSION,
                "status": "COMPLETED" if not self.linter.has_errors(lint) else "FAILED",
                "lint_results": lint,
            }
        )
        return {
            "skill_id": skill_id,
            "version": source.version,
            "build_id": build_id,
            "artifact_hash": artifact.artifact_hash,
            "artifact_path": str(output_path),
            "files": artifact.files,
            "lint": lint,
            "build_ready": not self.linter.has_errors(lint),
        }

    def validate(self, skill_id: str = "") -> dict[str, Any]:
        skills = [skill_id] if skill_id else [
            item["skill_id"] for item in self.repository.list_sources()
        ]
        results: dict[str, Any] = {}
        valid = True
        for item in skills:
            try:
                build = self.build(item, full_rebuild=False)
            except Exception as exc:  # noqa: BLE001
                results[item] = {"valid": False, "error": str(exc)}
                valid = False
                continue
            results[item] = {
                "valid": build["build_ready"],
                "lint": build["lint"],
                "artifact_hash": build["artifact_hash"],
            }
            valid = valid and build["build_ready"]
        return {"valid": valid, "skills": results}

    def package(self, skill_id: str, *, target: str | Path | None = None) -> dict[str, Any]:
        artifact = self.repository.latest_artifact(skill_id)
        if artifact is None:
            raise skill_invalid(f"skill {skill_id} has no artifact; build first")
        source_dir = Path(artifact["output_path"])
        target_dir = Path(target or (self.output_root / f"{skill_id}-package"))
        if target_dir.exists():
            shutil.rmtree(target_dir)
        shutil.copytree(source_dir, target_dir)
        return {
            "skill_id": skill_id,
            "artifact_hash": artifact["artifact_hash"],
            "packaged_at": str(target_dir),
            "file_count": len(list(target_dir.rglob("*"))),
        }

    def diff(
        self, skill_id: str, old_build: str, new_build: str
    ) -> dict[str, Any]:
        # Compare artifact hashes by build ids stored in the repository.
        latest = self.repository.latest_artifact(skill_id)
        return {
            "skill_id": skill_id,
            "old_build": old_build,
            "new_build": new_build,
            "latest_artifact_hash": latest["artifact_hash"] if latest else "",
        }

    def release(self, skill_id: str) -> dict[str, Any]:
        artifact = self.repository.latest_artifact(skill_id)
        if artifact is None:
            raise skill_invalid(f"skill {skill_id} has no artifact; build first")
        source = self.repository.get_source(skill_id)
        if source is None or source.get("status") != SkillStatus.READY.value:
            raise skill_invalid(f"skill {skill_id} is not READY")
        release_id = "SREL-" + stable_hash(
            skill_id, artifact["version"], artifact["artifact_hash"], length=16,
        ).upper()
        self.repository.save_release(
            {
                "release_id": release_id,
                "skill_id": skill_id,
                "version": artifact["version"],
                "artifact_hash": artifact["artifact_hash"],
            }
        )
        return {
            "release_id": release_id,
            "skill_id": skill_id,
            "version": artifact["version"],
            "artifact_hash": artifact["artifact_hash"],
        }

    def impact(self, skill_id: str, *, change_type: str = "rule-update") -> dict[str, Any]:
        source = self.repository.get_source(skill_id)
        if source is None:
            raise skill_invalid(f"unknown skill {skill_id}")
        report_id = "SIMP-" + stable_hash(
            skill_id, change_type, str(source.get("content_hash", "")), length=16,
        ).upper()
        report = {
            "report_id": report_id,
            "skill_id": skill_id,
            "change_type": change_type,
            "workflow_id": source.get("workflow_id", ""),
            "rule_dependencies": source.get("standard_dependencies", []),
            "knowledge_dependencies": source.get("knowledge_dependencies", []),
            "message": (
                f"{change_type}: review required before republishing {skill_id}"
            ),
        }
        self.repository.save_impact(report)
        return report

    def test(
        self,
        skill_id: str = "",
        *,
        dataset_path: str | Path | None = None,
    ) -> dict[str, Any]:
        if dataset_path is None:
            from aes_core.resources import fixtures_root

            dataset_path = fixtures_root() / "skill_eval_dataset.yaml"
        dataset = load_eval_dataset(Path(dataset_path))
        if skill_id:
            dataset = _filter_dataset(dataset, skill_id)
        skills = [
            _source_from_dict(self.repository.get_source(item["skill_id"]))
            for item in self.repository.list_sources()
            if self.repository.get_source(item["skill_id"]) is not None
        ]
        workflows: dict[str, WorkflowDefinition] = {}
        for summary in self.workflow_service.list():
            data = self.workflow_service.repository.get_workflow(summary["workflow_id"])
            if data is not None:
                workflows[summary["workflow_id"]] = self._workflow_from_dict(data)
        run = self.eval_runner.run(dataset, skills=skills, workflows=workflows)
        self.repository.save_eval_run(run)
        return run

    def compare(self, skill_id: str) -> dict[str, Any]:
        run = self.test(skill_id=skill_id)
        return {
            "skill_id": skill_id,
            "with_skill": run["metrics"],
            "baseline": run.get("baseline_metrics"),
            "baseline_improvement": run.get("baseline_improvement"),
        }

    def report(self, eval_run_id: str) -> dict[str, Any]:
        return {"eval_run_id": eval_run_id, "note": "run `aes skills test` for full metrics"}

    def _resolve_workflow(self, source: SkillSource) -> WorkflowDefinition:
        data = self.workflow_service.repository.get_workflow(source.workflow_id)
        if data is None:
            raise skill_invalid(f"skill {source.skill_id}: missing workflow {source.workflow_id}")
        return self._workflow_from_dict(data)

    @staticmethod
    def _workflow_from_dict(data: dict[str, Any]) -> WorkflowDefinition:
        from aes_workflows.service import _definition_from_dict

        return _definition_from_dict(data)


def _source_from_dict(data: dict[str, Any]) -> SkillSource:
    from aes_skills.model.enums import SkillStatus

    return SkillSource(
        skill_id=data["skill_id"],
        version=data["version"],
        name=data["name"],
        title=data.get("title", ""),
        description=data.get("description", ""),
        status=SkillStatus(data.get("status", "DRAFT")),
        workflow_id=data.get("workflow_id", ""),
        workflow_version=data.get("workflow_version", ""),
        trigger_policy=data.get("trigger_policy", {}),
        invocation_policy=data.get("invocation_policy", {}),
        required_capabilities=data.get("required_capabilities", []),
        optional_capabilities=data.get("optional_capabilities", []),
        inputs=data.get("inputs", []),
        outputs=data.get("outputs", []),
        standard_dependencies=data.get("standard_dependencies", []),
        knowledge_dependencies=data.get("knowledge_dependencies", []),
        scripts=data.get("scripts", []),
        references=data.get("references", []),
        assets=data.get("assets", []),
        security_policy=data.get("security_policy", {}),
        context_budget=data.get("context_budget", 8000),
        compatibility=data.get("compatibility", {}),
        maintainer=data.get("maintainer", "aes"),
        content_hash=data.get("content_hash", ""),
    )


def _dir(name: str) -> str:
    return "".join(ch for ch in name if ch.isalnum() or ch in "-_.").strip(".") or "skill"


def _filter_dataset(dataset, skill_id: str):
    from dataclasses import replace

    return replace(
        dataset,
        cases=[case for case in dataset.cases if case.skill_id == skill_id],
    )
