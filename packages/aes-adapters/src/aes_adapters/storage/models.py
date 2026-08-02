"""SQLAlchemy models for the S11 host and integration tables (migration 0011)."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from aes_storage.models.base import Base


class HostProductModel(Base):
    __tablename__ = "host_products"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    host_id: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    display_name: Mapped[str] = mapped_column(String(128), nullable=False)
    version_range: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class HostSurfaceModel(Base):
    __tablename__ = "host_surfaces"
    __table_args__ = (
        UniqueConstraint("host_id", "surface_id", name="uq_host_surface"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    host_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("host_products.host_id", ondelete="CASCADE"),
        nullable=False, index=True,
    )
    surface_id: Mapped[str] = mapped_column(String(64), nullable=False)
    label: Mapped[str] = mapped_column(String(128), nullable=False, default="")
    capabilities: Mapped[str] = mapped_column(Text, nullable=False, default="{}")


class HostInstallationModel(Base):
    __tablename__ = "host_installations"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    host_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("host_products.host_id", ondelete="CASCADE"),
        nullable=False, index=True,
    )
    surface_id: Mapped[str] = mapped_column(String(64), nullable=False)
    detected_version: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    installation_path: Mapped[str] = mapped_column(Text, nullable=False, default="")
    detected_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class HostDetectionRunModel(Base):
    __tablename__ = "host_detection_runs"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    run_id: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    allow_real: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    payload: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class HostCapabilitySnapshotModel(Base):
    __tablename__ = "host_capability_snapshots"
    __table_args__ = (
        UniqueConstraint("host_id", "surface_id", "snapshot_version", name="uq_host_capability_snapshot"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    snapshot_id: Mapped[str] = mapped_column(String(64), nullable=False)
    host_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    surface_id: Mapped[str] = mapped_column(String(64), nullable=False)
    snapshot_version: Mapped[str] = mapped_column(String(32), nullable=False, default="1")
    detected_version: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    detection_method: Mapped[str] = mapped_column(String(32), nullable=False, default="STATIC_REGISTRY")
    capabilities: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    confidence: Mapped[str] = mapped_column(String(16), nullable=False, default="LOW")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class AdapterRegistryModel(Base):
    __tablename__ = "adapter_registry"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    adapter_id: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    host_product: Mapped[str] = mapped_column(String(64), nullable=False)
    supported_surfaces: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    current_version: Mapped[str] = mapped_column(String(32), nullable=False)
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class AdapterVersionModel(Base):
    __tablename__ = "adapter_versions"
    __table_args__ = (
        UniqueConstraint("adapter_id", "version", name="uq_adapter_version"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    adapter_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("adapter_registry.adapter_id", ondelete="CASCADE"),
        nullable=False, index=True,
    )
    version: Mapped[str] = mapped_column(String(32), nullable=False)
    payload: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class HostArtifactBuildModel(Base):
    __tablename__ = "host_artifact_builds"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    build_id: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    adapter_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    canonical_skill_release: Mapped[str] = mapped_column(String(64), nullable=False)
    compiler_version: Mapped[str] = mapped_column(String(32), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="COMPLETED")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class HostArtifactModel(Base):
    __tablename__ = "host_artifacts"
    __table_args__ = (
        UniqueConstraint("adapter_id", "artifact_hash", name="uq_host_artifact_hash"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    host_artifact_id: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    adapter_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    adapter_version: Mapped[str] = mapped_column(String(32), nullable=False)
    host_product: Mapped[str] = mapped_column(String(64), nullable=False)
    host_surface: Mapped[str] = mapped_column(String(64), nullable=False)
    host_version: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    canonical_skill_release: Mapped[str] = mapped_column(String(64), nullable=False)
    artifact_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    payload: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class HostArtifactFileModel(Base):
    __tablename__ = "host_artifact_files"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    artifact_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("host_artifacts.host_artifact_id", ondelete="CASCADE"),
        nullable=False, index=True,
    )
    relative_path: Mapped[str] = mapped_column(String(255), nullable=False)
    sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    size: Mapped[int] = mapped_column(Integer, nullable=False, default=0)


class IntegrationPlanModel(Base):
    __tablename__ = "integration_plans"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    plan_id: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    host_installation: Mapped[str] = mapped_column(String(64), nullable=False)
    host_surface: Mapped[str] = mapped_column(String(64), nullable=False)
    scope: Mapped[str] = mapped_column(String(16), nullable=False)
    adapter_id: Mapped[str] = mapped_column(String(64), nullable=False)
    payload: Mapped[str] = mapped_column(Text, nullable=False)
    immutable: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class IntegrationApprovalModel(Base):
    __tablename__ = "integration_approvals"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    approval_id: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    plan_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("integration_plans.plan_id", ondelete="CASCADE"),
        nullable=False, index=True,
    )
    scope: Mapped[str] = mapped_column(String(16), nullable=False)
    decision: Mapped[str] = mapped_column(String(16), nullable=False, default="PENDING")
    reason: Mapped[str] = mapped_column(Text, nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class InstalledIntegrationModel(Base):
    __tablename__ = "installed_integrations"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    integration_id: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    host_product: Mapped[str] = mapped_column(String(64), nullable=False)
    host_surface: Mapped[str] = mapped_column(String(64), nullable=False)
    host_version: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    adapter_id: Mapped[str] = mapped_column(String(64), nullable=False)
    adapter_version: Mapped[str] = mapped_column(String(32), nullable=False)
    scope: Mapped[str] = mapped_column(String(16), nullable=False)
    canonical_skill_release: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    host_artifact_id: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    plan_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("integration_plans.plan_id", ondelete="SET NULL"),
        nullable=True, index=True,
    )
    mcp_server_version: Mapped[str] = mapped_column(String(32), nullable=False, default="")
    mcp_protocol_versions: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    configuration_hashes: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    backup_refs: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    capability_mapping: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    approved_operations: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    installed_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    verified_at: Mapped[datetime] = mapped_column(DateTime)
    verification_result: Mapped[str] = mapped_column(String(16), nullable=False, default="PENDING")


class IntegrationFileModel(Base):
    __tablename__ = "integration_files"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    integration_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("installed_integrations.integration_id", ondelete="CASCADE"),
        nullable=False, index=True,
    )
    path: Mapped[str] = mapped_column(Text, nullable=False)
    sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    kind: Mapped[str] = mapped_column(String(16), nullable=False, default="create")


class IntegrationManagedBlockModel(Base):
    __tablename__ = "integration_managed_blocks"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    integration_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("installed_integrations.integration_id", ondelete="CASCADE"),
        nullable=False, index=True,
    )
    path: Mapped[str] = mapped_column(Text, nullable=False)
    block_id: Mapped[str] = mapped_column(String(64), nullable=False)
    block_hash: Mapped[str] = mapped_column(String(64), nullable=False)


class IntegrationVerificationRunModel(Base):
    __tablename__ = "integration_verification_runs"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    verification_id: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    integration_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("installed_integrations.integration_id", ondelete="CASCADE"),
        nullable=False, index=True,
    )
    overall: Mapped[str] = mapped_column(String(16), nullable=False)
    real_host: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class IntegrationVerificationResultModel(Base):
    __tablename__ = "integration_verification_results"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    verification_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("integration_verification_runs.verification_id", ondelete="CASCADE"),
        nullable=False, index=True,
    )
    check_id: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False, default="")


class IntegrationBackupModel(Base):
    __tablename__ = "integration_backups"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    backup_id: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    integration_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("installed_integrations.integration_id", ondelete="CASCADE"),
        nullable=False, index=True,
    )
    backup_dir: Mapped[str] = mapped_column(Text, nullable=False)
    entries: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class IntegrationConflictModel(Base):
    __tablename__ = "integration_conflicts"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    plan_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("integration_plans.plan_id", ondelete="CASCADE"),
        nullable=False, index=True,
    )
    conflict_type: Mapped[str] = mapped_column(String(64), nullable=False)
    path: Mapped[str] = mapped_column(Text, nullable=False, default="")
    resolution: Mapped[str] = mapped_column(String(32), nullable=False, default="USER_DECISION")
    message: Mapped[str] = mapped_column(Text, nullable=False, default="")


class IntegrationUpgradeModel(Base):
    __tablename__ = "integration_upgrades"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    upgrade_id: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    integration_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("installed_integrations.integration_id", ondelete="CASCADE"),
        nullable=False, index=True,
    )
    from_version: Mapped[str] = mapped_column(String(32), nullable=False)
    to_version: Mapped[str] = mapped_column(String(32), nullable=False)
    payload: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class IntegrationUninstallModel(Base):
    __tablename__ = "integration_uninstalls"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    uninstall_id: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    integration_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("installed_integrations.integration_id", ondelete="CASCADE"),
        nullable=False, index=True,
    )
    removed_files: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    removed_blocks: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class HostEvalRunModel(Base):
    __tablename__ = "host_eval_runs"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    eval_run_id: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    host_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    surface_id: Mapped[str] = mapped_column(String(64), nullable=False)
    eval_type: Mapped[str] = mapped_column(String(32), nullable=False, default="ADAPTER_FIXTURE")
    payload: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class HostEvalResultModel(Base):
    __tablename__ = "host_eval_results"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    eval_run_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("host_eval_runs.eval_run_id", ondelete="CASCADE"),
        nullable=False, index=True,
    )
    metric_id: Mapped[str] = mapped_column(String(64), nullable=False)
    value: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    baseline: Mapped[float]
    detail: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
