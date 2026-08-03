"""Project Template Registry and transactional generation (S12 §10-§11)."""

from __future__ import annotations

import re
import shutil
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

from aes_core.fs.atomic import AtomicFileWriter
from aes_migration.model import content_hash
from aes_migration.storage.repository import MigrationRepository


def _new_id(prefix: str) -> str:
    return f"{prefix}-" + uuid.uuid4().hex[:12].upper()


_TOKEN = re.compile(r"\{\{\s*([A-Za-z0-9_.-]+)\s*\}\}")


@dataclass
class TemplateSpec:
    template_id: str
    version: str
    supported_profiles: list[str] = field(default_factory=list)
    supported_languages: list[str] = field(default_factory=list)
    files: dict[str, str] = field(default_factory=dict)

    def content_hash(self) -> str:
        return content_hash(
            {
                "template_id": self.template_id,
                "version": self.version,
                "supported_profiles": self.supported_profiles,
                "files": self.files,
            }
        )


def render_template(content: str, context: dict[str, Any]) -> str:
    def replace(match: re.Match[str]) -> str:
        key = match.group(1)
        value = context.get(key)
        if value is None:
            raise ValueError(f"unresolved template token {{{{{key}}}}}")
        return str(value)

    return _TOKEN.sub(replace, content)


class TemplateRegistry:
    """Loads, registers and composes project templates."""

    def __init__(self, repository: MigrationRepository | None = None) -> None:
        self.repository = repository
        self.templates: dict[str, TemplateSpec] = {}

    def load(self, root: str | Path) -> dict[str, TemplateSpec]:
        root = Path(root)
        loaded: dict[str, TemplateSpec] = {}
        for template_dir in sorted(root.iterdir()):
            if not template_dir.is_dir():
                continue
            metadata_path = template_dir / "template.yaml"
            if not metadata_path.exists():
                continue
            metadata = yaml.safe_load(metadata_path.read_text(encoding="utf-8")) or {}
            files: dict[str, str] = {}
            for rel in sorted(p.relative_to(template_dir) for p in template_dir.rglob("*") if p.is_file() and p.name != "template.yaml"):
                files[str(rel).replace("\\", "/")] = (template_dir / rel).read_text(encoding="utf-8")
            spec = TemplateSpec(
                template_id=str(metadata.get("template_id", template_dir.name)),
                version=str(metadata.get("version", "1.0.0")),
                supported_profiles=list(metadata.get("supported_profiles", [])),
                supported_languages=list(metadata.get("supported_languages", [])),
                files=files,
            )
            loaded[spec.template_id] = spec
            if self.repository is not None:
                self.repository.save_template(
                    spec.template_id,
                    spec.version,
                    {
                        "template_id": spec.template_id,
                        "version": spec.version,
                        "supported_profiles": spec.supported_profiles,
                        "content_hash": spec.content_hash(),
                    },
                )
        self.templates = loaded
        return loaded

    def compose(
        self,
        template_ids: list[str],
        context: dict[str, Any],
    ) -> dict[str, str]:
        """Compose templates deterministically; base-agent first; conflicts rejected."""
        ordered: list[str] = []
        for template_id in template_ids:
            if template_id not in self.templates:
                raise ValueError(f"unknown template {template_id!r}")
            if template_id not in ordered:
                ordered.append(template_id)
        if "base-agent" in self.templates and "base-agent" not in ordered:
            ordered.insert(0, "base-agent")
        rendered: dict[str, str] = {}
        conflicts: list[str] = []
        for template_id in ordered:
            spec = self.templates[template_id]
            for rel, raw in spec.files.items():
                content = render_template(raw, context)
                if rel.endswith(".tpl"):
                    rel = rel[: -len(".tpl")]
                if rel in rendered and rendered[rel] != content:
                    conflicts.append(rel)
                rendered[rel] = content
        if conflicts:
            raise ValueError(f"template composition conflicts: {conflicts}")
        return rendered

    def plan_generation(
        self,
        *,
        project_id: str,
        blueprint: dict[str, Any],
        template_ids: list[str],
        target_directory: str | Path,
        context: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        target = Path(target_directory).expanduser().resolve()
        if target.exists() and any(target.iterdir()):
            return {
                "generation_plan_id": _new_id("GPL"),
                "project_id": project_id,
                "blueprint_id": blueprint["blueprint_id"],
                "target_directory": str(target),
                "blocked": True,
                "reason": "target directory is not empty; default policy refuses to overwrite",
            }
        base_context = {
            "project_id": project_id,
            "project_name": project_id,
            "language": blueprint.get("language", "python"),
            "profiles": ", ".join(blueprint.get("selected_profiles", [])),
            "standard_release": blueprint.get("standard_release", ""),
            "standard_snapshot": blueprint.get("standard_snapshot", ""),
            "agent_topology": blueprint.get("agent_topology", "single"),
        }
        base_context.update(context or {})
        files = self.compose(template_ids, base_context)
        plan = {
            "generation_plan_id": _new_id("GPL"),
            "project_id": project_id,
            "blueprint_id": blueprint["blueprint_id"],
            "target_directory": str(target),
            "template_ids": template_ids,
            "context": base_context,
            "files": files,
            "blocked": False,
            "file_count": len(files),
            "content_hash": content_hash({"project_id": project_id, "files": files}),
        }
        if self.repository is not None:
            self.repository.save_generation_plan(plan)
        return plan


class TransactionalGenerator:
    """Writes a generation plan with S1 file transactions (all-or-nothing)."""

    def __init__(self, repository: MigrationRepository | None = None) -> None:
        self.repository = repository

    def generate(
        self,
        plan: dict[str, Any],
        *,
        approved: bool,
        dry_run: bool = False,
    ) -> dict[str, Any]:
        if plan.get("blocked"):
            return {"generated": False, "status": "BLOCKED", "reason": plan.get("reason")}
        if not approved:
            return {"generated": False, "status": "BLOCKED", "reason": "approval required"}
        target = Path(plan["target_directory"])
        if dry_run:
            return {
                "generated": False,
                "dry_run": True,
                "files": sorted(plan["files"]),
                "message": "dry run: no files written",
            }
        written: list[str] = []
        try:
            for rel in sorted(plan["files"]):
                path = target / rel
                path.parent.mkdir(parents=True, exist_ok=True)
                with AtomicFileWriter(path, mode="wb") as writer:
                    writer.write(plan["files"][rel].encode("utf-8"))
                written.append(str(path))
        except Exception as exc:
            for path in written:
                Path(path).unlink(missing_ok=True)
            return {"generated": False, "status": "ROLLED_BACK", "message": str(exc)}
        run = {
            "run_id": _new_id("GRUN"),
            "generation_plan_id": plan["generation_plan_id"],
            "status": "COMPLETED",
            "payload": {"written": written},
        }
        if self.repository is not None:
            self.repository.save_generation_run(run)
        return {"generated": True, "status": "GENERATED", "files": written}
