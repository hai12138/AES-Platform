"""New project creation orchestration (S12 §11-§12, §28)."""

from __future__ import annotations

import subprocess
import uuid
from pathlib import Path
from typing import Any

from aes_migration.enums import ProjectType
from aes_migration.model import content_hash
from aes_migration.storage.repository import MigrationRepository
from aes_migration.templates import TemplateRegistry, TransactionalGenerator


def _new_id(prefix: str) -> str:
    return f"{prefix}-" + uuid.uuid4().hex[:12].upper()


class ProjectService:
    """create -> blueprint -> generate -> accept for new projects."""

    def __init__(
        self,
        repository: MigrationRepository,
        *,
        templates: TemplateRegistry,
        generator: TransactionalGenerator,
    ) -> None:
        self.repository = repository
        self.templates = templates
        self.generator = generator

    def template_ids_for_blueprint(self, blueprint: dict[str, Any]) -> list[str]:
        mapping = {
            "rag-agent": ["rag-agent"],
            "tool-agent": ["tool-agent"],
            "coding-agent": ["coding-agent"],
            "multi-agent": ["multi-agent"],
            "high-risk-agent": ["high-risk-agent"],
            "base-agent": [],
        }
        ids = ["base-agent"]
        for profile in blueprint.get("selected_profiles", []):
            if profile in mapping:
                for extra in mapping[profile]:
                    if extra not in ids:
                        ids.append(extra)
        return ids

    def plan_generation(
        self,
        *,
        blueprint: dict[str, Any],
        target_directory: str | Path,
    ) -> dict[str, Any]:
        template_ids = self.template_ids_for_blueprint(blueprint)
        return self.templates.plan_generation(
            project_id=blueprint.get("project_id") or blueprint["project_intent"],
            blueprint=blueprint,
            template_ids=template_ids,
            target_directory=target_directory,
        )

    def generate(
        self,
        *,
        blueprint: dict[str, Any],
        generation_plan: dict[str, Any],
        approved: bool,
        dry_run: bool = False,
        git_init_approved: bool = False,
        lock_service: Any = None,
        audit_service: Any = None,
    ) -> dict[str, Any]:
        result = self.generator.generate(
            generation_plan, approved=approved, dry_run=dry_run
        )
        if not result.get("generated"):
            return result
        root = Path(generation_plan["target_directory"])
        lock = None
        if lock_service is not None:
            lock = lock_service.build(
                project_id=generation_plan["project_id"],
                blueprint=blueprint,
                version="1.0.0",
            )
            lock_service.write(root, lock)
        if git_init_approved and not (root / ".git").exists():
            subprocess.run(
                ["git", "init", str(root)],
                capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60, check=False,
            )
        acceptance = {
            "acceptance_id": _new_id("ACC"),
            "project_id": generation_plan["project_id"],
            "acceptance_type": "NEW_PROJECT",
            "status": "PENDING",
            "payload": {
                "generation_plan_id": generation_plan["generation_plan_id"],
                "generated_files": result["files"],
            },
        }
        self.repository.save_acceptance(acceptance)
        return {**result, "acceptance_id": acceptance["acceptance_id"], "lock": lock}

    def accept_new_project(
        self,
        *,
        acceptance_id: str,
        project_root: str | Path,
        static_audit_ok: bool,
        runtime_ok: bool,
        release_gate: str,
        reason: str = "",
    ) -> dict[str, Any]:
        if not static_audit_ok or not runtime_ok or release_gate not in ("ALLOW", "REVIEW_REQUIRED"):
            return {
                "acceptance_id": acceptance_id,
                "status": "BLOCKED",
                "reason": "acceptance gates not satisfied",
            }
        updated = self.repository.update_acceptance(
            acceptance_id,
            status="ACCEPTED",
            payload={"reason": reason, "release_gate": release_gate},
        )
        if not updated:
            acceptance = {
                "acceptance_id": acceptance_id,
                "project_id": Path(project_root).name,
                "acceptance_type": "NEW_PROJECT",
                "status": "ACCEPTED",
                "payload": {"reason": reason, "release_gate": release_gate},
            }
            self.repository.save_acceptance(acceptance)
        return {"acceptance_id": acceptance_id, "status": "ACCEPTED"}
