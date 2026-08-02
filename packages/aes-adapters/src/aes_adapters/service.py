"""IntegrationService: detect -> plan -> approve -> install -> verify (S11)."""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from aes_adapters.adapters import ADAPTERS, HostArtifactCompiler, parse_skill_dir
from aes_adapters.detect import HostDetector
from aes_adapters.install import TransactionalInstaller, Uninstaller
from aes_adapters.model import IntegrationLock, IntegrationPlan
from aes_adapters.plan import IntegrationPlanner
from aes_adapters.storage.repository import HostAdapterRepository
from aes_adapters.verify import IntegrationVerifier


def _utcnow() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="microseconds")


def _new_id(prefix: str) -> str:
    return f"{prefix}-" + uuid.uuid4().hex[:12].upper()


class IntegrationService:
    """Orchestrates host integration; also serves as the MCP integration backend."""

    def __init__(
        self,
        repository: HostAdapterRepository,
        *,
        state_root: str | Path,
        allow_real: bool = False,
    ) -> None:
        self.repository = repository
        self.state_root = Path(state_root)
        self.state_root.mkdir(parents=True, exist_ok=True)
        self.detector = HostDetector(allow_real=allow_real)
        self.planner = IntegrationPlanner()
        self.compiler = HostArtifactCompiler(output_root=self.state_root / "artifacts")
        self.installer = TransactionalInstaller(backup_root=self.state_root / "backups")
        self.uninstaller = Uninstaller(backup_root=self.state_root / "backups")
        self.verifier = IntegrationVerifier()
        for adapter in ADAPTERS.values():
            self.repository.register_adapter(
                adapter.spec.adapter_id,
                adapter.spec.host_product,
                adapter.spec.supported_surfaces,
                adapter.spec.version,
            )

    # ---- detection / capability ------------------------------------------

    def detect(self, host: str = "") -> dict[str, Any]:
        result = self.detector.detect(host)
        run_id = _new_id("HDET")
        self.repository.save_detection_run(
            run_id=run_id,
            allow_real=self.detector.allow_real,
            payload=result,
        )
        for run in result["detection_runs"]:
            snapshot = dict(run)
            snapshot["snapshot_id"] = f"CS-{abs(hash(run['host_id'] + run['surface_id'])) & 0xFFFFFF:06X}"
            self.repository.save_capability_snapshot(snapshot)
        result["detection_run_id"] = run_id
        return result

    def capabilities(self, host: str, surface: str = "") -> dict[str, Any]:
        product = self.detector.detect(host)
        runs = product.get("detection_runs", [])
        if surface:
            runs = [r for r in runs if r["surface_id"] == surface]
        if not runs:
            return {
                "host": host,
                "surface": surface,
                "status": "UNKNOWN",
                "capabilities": {},
            }
        capabilities = runs[0].get("capabilities", {})
        return {
            "host": host,
            "surface": surface or runs[0]["surface_id"],
            "detected_version": runs[0].get("detected_version", ""),
            "detection_method": runs[0].get("detection_method", "STATIC_REGISTRY"),
            "capabilities": capabilities,
            "unsupported": [
                key for key, value in capabilities.items()
                if value in ("UNSUPPORTED", "UNKNOWN")
            ],
        }

    def host(self, host_id: str) -> dict[str, Any]:
        return self.capabilities(host_id)

    def adapters(self) -> list[dict[str, Any]]:
        return self.repository.list_adapters()

    # ---- planning ---------------------------------------------------------

    def plan(
        self,
        *,
        host: str,
        scope: str = "project",
        skills: list[str] | None = None,
        target_root: str | Path | None = None,
        adapter_id: str = "",
        canonical_root: str | Path | None = None,
        surface: str = "",
    ) -> IntegrationPlan:
        if target_root is None:
            raise ValueError("target_root is required to build an integration plan")
        canonical_root = Path(canonical_root or "skills").expanduser().resolve()
        skill_dirs = self._resolve_skill_dirs(canonical_root, skills)
        plan = self.planner.plan(
            host=host,
            surface=surface,
            scope=scope,
            adapter_id=adapter_id,
            target_root=target_root,
            canonical_artifacts=skill_dirs,
            detected_version=self._detected_version(host),
        )
        self.repository.save_plan(plan)
        return plan

    def _resolve_skill_dirs(self, canonical_root: Path, skills: list[str] | None) -> list[Path]:
        if not canonical_root.exists():
            raise ValueError(f"canonical skill root not found: {canonical_root}")
        if skills:
            dirs = []
            for skill_id in skills:
                candidates = list(canonical_root.glob(f"{skill_id}/SKILL.md"))
                if not candidates:
                    candidates = list(canonical_root.rglob(f"**/{skill_id}/SKILL.md"))
                if not candidates:
                    raise ValueError(f"skill {skill_id!r} not found under {canonical_root}")
                dirs.append(candidates[0].parent)
            return dirs
        return [
            skill_md.parent
            for skill_md in sorted(canonical_root.rglob("SKILL.md"))
        ]

    def _detected_version(self, host: str) -> str:
        result = self.detector.detect(host)
        runs = result.get("detection_runs", [])
        return runs[0].get("detected_version", "") if runs else ""

    # ---- approval ---------------------------------------------------------

    def approve(self, plan_id: str, *, reason: str) -> dict[str, Any]:
        approval_id = _new_id("IAP")
        plan = self.repository.get_plan(plan_id)
        if plan is None:
            raise ValueError(f"unknown plan {plan_id}")
        self.repository.save_approval(
            approval_id=approval_id,
            plan_id=plan_id,
            scope=plan.scope,
            decision="APPROVED",
            reason=reason,
        )
        return {"approval_id": approval_id, "plan_id": plan_id, "decision": "APPROVED"}

    def approval_status(self, approval_id: str) -> dict[str, Any] | None:
        return self.repository.get_approval(approval_id)

    # ---- install ----------------------------------------------------------

    def install(
        self,
        *,
        host: str,
        scope: str = "project",
        approved: bool = False,
        dry_run: bool = False,
        target_root: str | Path | None = None,
        canonical_root: str | Path | None = None,
        skills: list[str] | None = None,
        plan_id: str = "",
    ) -> dict[str, Any]:
        plan = self.repository.get_plan(plan_id) if plan_id else self.plan(
            host=host,
            scope=scope,
            skills=skills,
            target_root=target_root,
            canonical_root=canonical_root,
        )
        # Compile host artifacts for provenance.
        artifact_ids: list[str] = []
        artifact_hashes: dict[str, str] = {}
        for skill_dir in self._resolve_skill_dirs(
            Path(canonical_root or "skills").expanduser().resolve(), skills
        ):
            artifact = self.compiler.compile_skill(
                adapter_id=plan.adapter_id,
                skill_dir=skill_dir,
                canonical_skill_release=plan.scope,
            )
            self.repository.save_host_artifact(
                artifact,
                files={
                    rel: (self.state_root / "artifacts" / plan.adapter_id / parse_skill_dir(skill_dir).name / rel).read_text(encoding="utf-8")
                    for rel in artifact.generated_files
                },
                build_id=_new_id("HB"),
            )
            artifact_ids.append(artifact.host_artifact_id)
            artifact_hashes[artifact.host_artifact_id] = artifact.artifact_hash
        result = self.installer.install(
            plan,
            approved=approved,
            dry_run=dry_run,
        )
        if result.get("installed"):
            created_paths = {str(Path(e["path"])) for e in plan.files_to_create}
            installed_files = [
                path for path in result["files"] if path in created_paths
            ]
            lock = IntegrationLock(
                integration_id=_new_id("INT"),
                host_product=host,
                host_surface=plan.host_surface,
                host_version=plan.detected_version,
                adapter_id=plan.adapter_id,
                adapter_version=ADAPTERS[plan.adapter_id].spec.version,
                scope=scope,
                canonical_skill_release=plan.scope,
                host_artifact_id=artifact_ids[0] if artifact_ids else "",
                mcp_server_version="0.1.0",
                mcp_protocol_versions=["2025-11-25", "2026-07-28"],
                installed_files=installed_files,
                managed_blocks=[b["block_id"] for b in plan.managed_blocks],
                configuration_hashes=result["file_hashes"],
                backup_refs=[result.get("backup_id", "")],
                capability_mapping=plan.capability_mapping,
                approved_operations=["install"],
                installed_at=_utcnow(),
                verified_at="",
                verification_result="PENDING",
            )
            blocks = [
                {
                    "path": b["path"],
                    "block_id": b["block_id"],
                    "block_hash": self._block_hash(b),
                }
                for b in plan.managed_blocks
            ]
            files = [
                {
                    "path": path,
                    "sha256": result["file_hashes"].get(path, ""),
                    "kind": "create",
                }
                for path in installed_files
            ]
            backup = None
            if result.get("backup_dir"):
                backup = {
                    "backup_id": result["backup_id"],
                    "dir": result["backup_dir"],
                    "entries": result.get("backup_entries", []),
                }
            self.repository.save_integration(
                lock,
                files=files,
                blocks=blocks,
                backup=backup,
                conflicts=plan.conflicts,
                plan_id=plan.plan_id,
            )
            result["integration_id"] = lock.integration_id
            result["host_artifact_ids"] = artifact_ids
            result["plan_id"] = plan.plan_id
        return result

    @staticmethod
    def _block_hash(block: dict[str, Any]) -> str:
        import hashlib

        path = Path(block["path"])
        if not path.exists():
            return ""
        from aes_adapters.config import managed_block_hash

        return managed_block_hash(path.read_text(encoding="utf-8"), block["block_id"])

    # ---- verify -----------------------------------------------------------

    def verify(
        self,
        *,
        host: str,
        scope: str = "project",
        real_host: bool = False,
        fixture_skills_dir: Path | None = None,
    ) -> dict[str, Any]:
        integration = self.repository.get_integration(host, self._surface_for(host), scope)
        if integration is None:
            return {"verification_id": "", "error": "no installed integration found"}
        plan = self.repository.get_plan(integration.get("plan_id") or "")
        if plan is None:
            return {"verification_id": "", "error": "integration has no stored plan; re-install first"}
        result = self.verifier.verify(
            plan,
            real_host=real_host,
            fixture_skills_dir=fixture_skills_dir,
        )
        self.repository.save_verification(
            verification_id=result["verification_id"],
            integration_id=integration["integration_id"],
            overall=result["overall"],
            real_host=real_host,
            results=result["results"],
        )
        return {"integration_id": integration["integration_id"], **result}

    def _surface_for(self, host: str) -> str:
        result = self.detector.detect(host)
        runs = result.get("detection_runs", [])
        return runs[0]["surface_id"] if runs else "cli"

    # ---- repair / upgrade / uninstall ------------------------------------

    def repair(self, *, host: str, scope: str = "project") -> dict[str, Any]:
        integration = self.repository.get_integration(host, self._surface_for(host), scope)
        if integration is None:
            return {"repaired": False, "message": "no installed integration"}
        result = self.install(
            host=host,
            scope=scope,
            approved=True,
            target_root=self._integration_root(integration),
        )
        verified = self.verify(host=host, scope=scope)
        return {"repaired": result.get("installed", False), "verify": verified}

    def upgrade(self, *, host: str, scope: str = "project") -> dict[str, Any]:
        integration = self.repository.get_integration(host, self._surface_for(host), scope)
        if integration is None:
            return {"upgraded": False, "message": "no installed integration"}
        result = self.install(
            host=host,
            scope=scope,
            approved=True,
            target_root=self._integration_root(integration),
        )
        self.repository.save_upgrade(
            integration_id=integration["integration_id"],
            from_version=integration["adapter_version"],
            to_version=ADAPTERS[integration["adapter_id"]].spec.version,
            payload={"new_integration_id": result.get("integration_id", "")},
        )
        return {"upgraded": result.get("installed", False), "result": result}

    @staticmethod
    def _integration_root(integration: dict[str, Any]) -> Path:
        import os

        paths = [Path(item["path"]) for item in integration.get("files", [])]
        if not paths:
            return Path.cwd()
        parents = [str(path.parent.resolve()) for path in paths]
        common = os.path.commonpath(parents)
        root = Path(common)
        while not any(root in path.parents for path in paths) and root != root.parent:
            root = root.parent
        return root

    def uninstall(
        self,
        *,
        host: str,
        scope: str = "project",
        approved: bool = False,
        dry_run: bool = False,
    ) -> dict[str, Any]:
        integration = self.repository.get_integration(host, self._surface_for(host), scope)
        if integration is None:
            return {"uninstalled": False, "message": "no installed integration"}
        plan = IntegrationPlan(
            plan_id=integration.get("plan_id") or _new_id("IPL"),
            host_installation=host,
            host_surface=integration["host_surface"],
            scope=scope,
            detected_version=integration["host_version"],
            adapter_id=integration["adapter_id"],
            capability_mapping=integration["capability_mapping"],
        )
        result = self.uninstaller.uninstall(
            plan,
            installed_files=[f["path"] for f in integration.get("files", [])],
            managed_blocks=integration.get("managed_blocks", []),
            approved=approved,
            dry_run=dry_run,
        )
        if result.get("uninstalled"):
            self.repository.save_uninstall(
                integration_id=integration["integration_id"],
                removed_files=result["removed_files"],
                removed_blocks=result["removed_blocks"],
            )
            self.repository.delete_integration(integration["integration_id"])
        return result

    # ---- status -----------------------------------------------------------

    def status(self, host: str = "") -> dict[str, Any]:
        integrations = self.repository.list_integrations(host)
        return {
            "host": host or "all",
            "integrations": integrations,
            "count": len(integrations),
        }

    def diff_plans(self, old_plan_id: str, new_plan_id: str) -> dict[str, Any]:
        old = self.repository.get_plan(old_plan_id)
        new = self.repository.get_plan(new_plan_id)
        if old is None or new is None:
            raise ValueError("plan not found")
        old_files = {e["path"]: e.get("content", "") for e in old.files_to_create}
        new_files = {e["path"]: e.get("content", "") for e in new.files_to_create}
        changed = [
            path
            for path in sorted(set(old_files) | set(new_files))
            if old_files.get(path) != new_files.get(path)
        ]
        return {
            "old_plan": old.plan_id,
            "new_plan": new.plan_id,
            "changed_files": changed,
            "removed_files": sorted(set(old_files) - set(new_files)),
            "added_files": sorted(set(new_files) - set(old_files)),
        }
