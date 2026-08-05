"""ProductServices: wires S0-S12 application services with the S13 product runtime."""

from __future__ import annotations

import uuid
from pathlib import Path
from typing import Any

from aes_adapters.service import IntegrationService
from aes_adapters.storage.repository import HostAdapterRepository
from aes_api.backup import BackupService
from aes_api.dirs import ProductDirs, resolve_dirs
from aes_api.operations import OperationManager
from aes_api.release import ArtifactSigner
from aes_api.runtime import AESRuntime
from aes_api.secrets import SecretRedactor
from aes_api.storage.repository import ProductRepository
from aes_api.update import UpdateService
from aes_api.version import PRODUCT_VERSION
from aes_mcp.services import default_services
from aes_migration.storage.repository import MigrationRepository
from aes_storage.engine import create_engine, is_initialized, open_storage
from aes_storage.migrate import upgrade_to_head
from aes_validator.storage.repository import ValidatorRepository


def _new_id(prefix: str) -> str:
    return f"{prefix}-" + uuid.uuid4().hex[:12].upper()


class ProductServices:
    def __init__(
        self,
        *,
        storage_url: str,
        dirs: ProductDirs,
        repo_root: str | Path,
        web_assets_dir: str | Path | None = None,
    ) -> None:
        self.storage_url = storage_url
        self.dirs = dirs
        self.repo_root = Path(repo_root)
        self.web_assets_dir = Path(web_assets_dir) if web_assets_dir else None
        self.redactor = SecretRedactor()
        self.operations = OperationManager()
        self.signer = ArtifactSigner()
        self._storage_handle = None

        self.repository = MigrationRepository(self._open())
        self.product_repository = ProductRepository(self._open())
        self.core = default_services(
            self._open(),
            skills_root=self.repo_root / "skills",
            workflows_root=self.repo_root / "registry" / "workflows",
            output_root=self.dirs.artifacts,
        )
        self.core.register_workflows_and_skills()
        self.standards = self.core.standards_service
        self.knowledge = self.core.knowledge_repository
        self.workflows = self.core.workflow_service
        self.skills = self.core.skill_service
        self.experiments = self.core.experiment_service
        self.retrieval = self.core
        self.validator = ValidatorRepository(self._open())
        self.evaluation = self.core.evaluation_service
        self.migration_repository = MigrationRepository(self._open())
        self.integration = IntegrationService(
            HostAdapterRepository(self._open()),
            state_root=self.dirs.data / "integrations",
        )
        self.runtime = AESRuntime(
            dirs=self.dirs,
            storage_url=storage_url,
            web_assets_dir=self.web_assets_dir,
        )
        self.health = self.runtime.health
        self.backup = BackupService(
            dirs=self.dirs,
            storage_url=storage_url,
            repository=self.product_repository,
        )
        self.update = UpdateService(
            dirs=self.dirs,
            backup_service=self.backup,
            health=self.health,
            signer=self.signer,
            repository=self.product_repository,
        )
        self._e3 = None

    @property
    def e3(self):
        """Lazily built S13 E3 generic orchestration (hosts/providers/tasks)."""
        if self._e3 is None:
            from aes_api.e3 import E3Repository, OrchestrationService
            from aes_api.e3.hosts import (
                ClaudeCodeAgentHost,
                CommandAgentHost,
                FixtureAgentHost,
            )
            from aes_api.e3.providers import (
                DeterministicProvider,
                OpenAICompatibleProvider,
                default_provider_profiles,
            )
            from aes_api.e3.registries import (
                AgentHostRegistry,
                ModelProviderRegistry,
                ProviderProfileRegistry,
            )
            from aes_inspector.storage.repository import InspectorRepository

            repo = E3Repository(self._open())
            inspector_repo = InspectorRepository(self._open())

            host_registry = AgentHostRegistry()
            host_registry.register(FixtureAgentHost())
            host_registry.register(CommandAgentHost())
            host_registry.register(ClaudeCodeAgentHost())

            provider_registry = ModelProviderRegistry()
            provider_registry.register(DeterministicProvider())
            # The orchestration resolves secret references itself before calling
            # a provider; the adapter resolver is only an env fallback.
            provider_registry.register(
                OpenAICompatibleProvider(secret_resolver=lambda ref: "")
            )

            profile_registry = ProviderProfileRegistry()
            for profile in default_provider_profiles():
                profile_registry.register(profile)

            def resolve_project(project_id: str):
                record = inspector_repo.get_project(project_id)
                if record is None or not record.get("root_path"):
                    raise ValueError("project path unavailable")
                return record["root_path"]

            self._e3 = OrchestrationService(
                repo=repo,
                host_registry=host_registry,
                provider_registry=provider_registry,
                profile_registry=profile_registry,
                data_root=self.dirs.data,
                project_resolver=resolve_project,
                redactor=self.redactor,
                settings_lookup=self._settings_value,
            )
        return self._e3

    def _settings_value(self, key: str) -> str:
        for row in self.product_repository.list_product_settings():
            if row.get("key") == key:
                return str(row.get("value") or "")
        return ""

    def _open(self):
        if self._storage_handle is None:
            if not is_initialized(create_engine(self.storage_url)):
                upgrade_to_head(self.storage_url)
            self._storage_handle = open_storage(self.storage_url)
        return self._storage_handle

    def setup_status(self) -> dict[str, Any]:
        initialized = is_initialized(create_engine(self.storage_url))
        health = self.health.check()
        return {
            "initialized": initialized,
            "product_version": PRODUCT_VERSION,
            "mode": self.dirs.mode,
            "health": health["overall"],
        }

    def ensure_standard_release(self) -> dict[str, Any]:
        """Idempotently seed the curated standards and initial release.

        The DB schema may exist (migrations auto-run at startup) before the
        standard release has been seeded, which would make ``aes audit`` fail
        with a cryptic "no standard release" error. Seeding is idempotent, so
        this can safely be called before creating an audit.
        """
        return self._ensure_standard_release()

    def setup_run(self, *, mode: str = "standard") -> dict[str, Any]:
        self.dirs.ensure()
        self._open()
        self.core.register_workflows_and_skills()
        self._ensure_standard_release()
        health = self.health.check()
        run = {
            "setup_run_id": _new_id("SET"),
            "mode": mode,
            "status": "COMPLETED" if health["overall"] in ("OK", "DEGRADED") else "FAILED",
            "payload": {"health": health, "product_version": PRODUCT_VERSION},
        }
        self.product_repository.save_setup_run(run)
        return run

    def _ensure_standard_release(self) -> dict[str, Any]:
        """Seed curated standards and create the initial 1.0.0 release.

        A fresh install must be able to run `aes audit` immediately after
        Setup; the audit resolves rules through a Standard Release.
        """
        from datetime import datetime, timezone

        from aes_core.resources import standards_root
        from aes_standards.model.enums import ReleaseStatus
        from aes_standards.model.types import StandardRelease, StandardSnapshot

        repository = self.standards.repository
        existing = repository.get_release("1.0.0")
        if existing is not None:
            return {"status": "EXISTS", "release": "1.0.0"}
        self.standards.seed_from_directory(standards_root())

        def rule_dict(rule: Any) -> dict[str, Any]:
            verification = getattr(rule, "verification", {})
            if hasattr(verification, "to_dict"):
                verification = verification.to_dict()
            elif hasattr(verification, "__dict__"):
                verification = vars(verification)
            return {
                "rule_id": rule.rule_id,
                "rule_version": rule.rule_version,
                "title": rule.title,
                "description": rule.description,
                "level": rule.level.value if hasattr(rule.level, "value") else str(rule.level),
                "status": rule.status.value if hasattr(rule.status, "value") else str(rule.status),
                "category": rule.category,
                "domain": rule.domain,
                "scope": rule.scope,
                "applies_to": rule.applies_to,
                "requirement": rule.requirement,
                "rationale": rule.rationale,
                "risk": rule.risk,
                "remediation": rule.remediation,
                "verification": verification or {},
                "evidence_level": rule.evidence_level.value
                if hasattr(rule.evidence_level, "value")
                else str(rule.evidence_level),
                "parameters": rule.parameters or {},
            }

        rules = [rule_dict(rule) for rule in repository.list_rules()]
        rule_ids = sorted({item["rule_id"] for item in rules})
        profile_ids = sorted({profile.profile_id for profile in repository.list_profiles()})
        content_hash = _new_id("STD").replace("-", "").lower()[:16]
        snapshot_id = "SNAP-" + content_hash.upper()
        now = datetime.now(timezone.utc).replace(tzinfo=None)
        repository.create_snapshot(
            StandardSnapshot(
                snapshot_id=snapshot_id,
                release_version="1.0.0",
                rules=rules,
                profiles=[{"profile_id": pid} for pid in profile_ids],
                content_hash=content_hash,
                created_at=now,
            )
        )
        repository.create_release(
            StandardRelease(
                release_id="REL-1.0.0",
                version="1.0.0",
                title="AES 1.0.0",
                description="Curated standards bundled with AES Lab 1.0.0",
                status=ReleaseStatus.RELEASED,
                rule_ids=rule_ids,
                profile_ids=profile_ids,
                snapshot_id=snapshot_id,
                content_hash=content_hash,
                created_at=now,
            )
        )
        return {
            "status": "CREATED",
            "release": "1.0.0",
            "snapshot": snapshot_id,
            "rules": len(rule_ids),
            "profiles": len(profile_ids),
        }


def build_product_services(
    *,
    install_root: str | Path,
    data_root: str | Path | None = None,
    mode: str = "standard",
    web_assets_dir: str | Path | None = None,
) -> ProductServices:
    """Build ProductServices for CLI/API use with the standard local layout."""
    from aes_core.resources import resources_root

    repo_root = resources_root()
    dirs = resolve_dirs(install_root=install_root, data_root=data_root, mode=mode)
    dirs.ensure()
    storage_url = f"sqlite:///{(dirs.data / 'aes.sqlite3').as_posix()}"
    return ProductServices(
        storage_url=storage_url,
        dirs=dirs,
        repo_root=repo_root,
        web_assets_dir=web_assets_dir,
    )
