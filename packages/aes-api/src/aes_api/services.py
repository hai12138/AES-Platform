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

    def setup_run(self, *, mode: str = "standard") -> dict[str, Any]:
        self.dirs.ensure()
        self._open()
        self.core.register_workflows_and_skills()
        health = self.health.check()
        run = {
            "setup_run_id": _new_id("SET"),
            "mode": mode,
            "status": "COMPLETED" if health["overall"] in ("OK", "DEGRADED") else "FAILED",
            "payload": {"health": health, "product_version": PRODUCT_VERSION},
        }
        self.product_repository.save_setup_run(run)
        return run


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
