"""HostAdapterRepository: persistence for S11 host/integration records."""

from __future__ import annotations

import json
import uuid
from datetime import datetime
from typing import Any

from aes_storage.engine import StorageHandle
from sqlalchemy import select

from aes_adapters.model import HostArtifact, IntegrationLock, IntegrationPlan
from aes_adapters.storage.models import (
    AdapterRegistryModel,
    AdapterVersionModel,
    HostArtifactBuildModel,
    HostArtifactFileModel,
    HostArtifactModel,
    HostCapabilitySnapshotModel,
    HostDetectionRunModel,
    HostEvalResultModel,
    HostEvalRunModel,
    InstalledIntegrationModel,
    IntegrationApprovalModel,
    IntegrationBackupModel,
    IntegrationConflictModel,
    IntegrationFileModel,
    IntegrationManagedBlockModel,
    IntegrationPlanModel,
    IntegrationUninstallModel,
    IntegrationUpgradeModel,
    IntegrationVerificationResultModel,
    IntegrationVerificationRunModel,
)


def _now() -> datetime:
    return datetime.now().astimezone().replace(tzinfo=None)


def _new_id(prefix: str) -> str:
    return f"{prefix}-" + uuid.uuid4().hex[:12].upper()


class HostAdapterRepository:
    def __init__(self, handle: StorageHandle) -> None:
        self.handle = handle

    # ---- adapters -------------------------------------------------------
    def register_adapter(self, adapter_id: str, host_product: str, surfaces: list[str], version: str) -> None:
        with self.handle.session_factory() as session:
            existing = session.execute(
                select(AdapterRegistryModel).where(
                    AdapterRegistryModel.adapter_id == adapter_id
                )
            ).scalar_one_or_none()
            if existing is None:
                session.add(
                    AdapterRegistryModel(
                        id=_new_id("ADP"),
                        adapter_id=adapter_id,
                        host_product=host_product,
                        supported_surfaces=json.dumps(surfaces),
                        current_version=version,
                        enabled=True,
                        created_at=_now(),
                    )
                )
            else:
                existing.current_version = version
            session.commit()

    def list_adapters(self) -> list[dict[str, Any]]:
        with self.handle.session_factory() as session:
            rows = session.execute(
                select(AdapterRegistryModel).order_by(AdapterRegistryModel.adapter_id)
            ).scalars().all()
            return [
                {
                    "adapter_id": row.adapter_id,
                    "host_product": row.host_product,
                    "supported_surfaces": json.loads(row.supported_surfaces),
                    "current_version": row.current_version,
                    "enabled": row.enabled,
                }
                for row in rows
            ]

    # ---- detection / capability snapshots --------------------------------
    def save_detection_run(self, *, run_id: str, allow_real: bool, payload: dict[str, Any]) -> None:
        with self.handle.session_factory() as session:
            session.add(
                HostDetectionRunModel(
                    id=_new_id("HDET"),
                    run_id=run_id,
                    allow_real=allow_real,
                    payload=json.dumps(payload, default=str),
                    created_at=_now(),
                )
            )
            session.commit()

    def save_capability_snapshot(self, snapshot: dict[str, Any]) -> None:
        with self.handle.session_factory() as session:
            # Upsert on (host_id, surface_id, snapshot_version): a re-detection
            # must replace the previous snapshot instead of violating the
            # UNIQUE constraint.
            stale = session.scalars(
                select(HostCapabilitySnapshotModel).where(
                    HostCapabilitySnapshotModel.host_id == snapshot["host_id"],
                    HostCapabilitySnapshotModel.surface_id == snapshot["surface_id"],
                    HostCapabilitySnapshotModel.snapshot_version == "1",
                )
            ).all()
            for row in stale:
                session.delete(row)
            session.flush()
            session.add(
                HostCapabilitySnapshotModel(
                    id=_new_id("HCAP"),
                    snapshot_id=snapshot.get("snapshot_id") or _new_id("CS"),
                    host_id=snapshot["host_id"],
                    surface_id=snapshot["surface_id"],
                    snapshot_version="1",
                    detected_version=snapshot.get("detected_version", ""),
                    detection_method=snapshot.get("detection_method", "STATIC_REGISTRY"),
                    capabilities=json.dumps(snapshot.get("capabilities", {}), default=str),
                    confidence=snapshot.get("confidence", "LOW"),
                    created_at=_now(),
                )
            )
            session.commit()

    def latest_capability(self, host_id: str, surface_id: str) -> dict[str, Any] | None:
        with self.handle.session_factory() as session:
            row = session.execute(
                select(HostCapabilitySnapshotModel)
                .where(
                    HostCapabilitySnapshotModel.host_id == host_id,
                    HostCapabilitySnapshotModel.surface_id == surface_id,
                )
                .order_by(HostCapabilitySnapshotModel.created_at.desc())
            ).scalars().first()
            if row is None:
                return None
            return {
                "snapshot_id": row.snapshot_id,
                "host_id": row.host_id,
                "surface_id": row.surface_id,
                "detected_version": row.detected_version,
                "detection_method": row.detection_method,
                "capabilities": json.loads(row.capabilities),
                "confidence": row.confidence,
            }

    # ---- host artifacts ---------------------------------------------------
    def save_host_artifact(self, artifact: HostArtifact, *, files: dict[str, str], build_id: str) -> None:
        with self.handle.session_factory() as session:
            existing = session.execute(
                select(HostArtifactModel).where(
                    HostArtifactModel.host_artifact_id == artifact.host_artifact_id
                )
            ).scalar_one_or_none()
            if existing is not None:
                return
            session.add(
                HostArtifactModel(
                    id=_new_id("HART"),
                    host_artifact_id=artifact.host_artifact_id,
                    adapter_id=artifact.adapter_id,
                    adapter_version=artifact.adapter_version,
                    host_product=artifact.host_product,
                    host_surface=artifact.host_surface,
                    host_version=artifact.host_version,
                    canonical_skill_release=artifact.canonical_skill_release,
                    artifact_hash=artifact.artifact_hash,
                    payload=json.dumps(artifact.to_dict(), default=str),
                    created_at=_now(),
                )
            )
            session.commit()
            session.add(
                HostArtifactBuildModel(
                    id=_new_id("HB"),
                    build_id=build_id,
                    adapter_id=artifact.adapter_id,
                    canonical_skill_release=artifact.canonical_skill_release,
                    compiler_version=artifact.adapter_version,
                    status="COMPLETED",
                    created_at=_now(),
                )
            )
            for rel, content in files.items():
                import hashlib

                session.add(
                    HostArtifactFileModel(
                        id=_new_id("HAF"),
                        artifact_id=artifact.host_artifact_id,
                        relative_path=rel,
                        sha256=hashlib.sha256(content.encode("utf-8")).hexdigest(),
                        size=len(content.encode("utf-8")),
                    )
                )
            session.commit()

    def get_host_artifact(self, host_artifact_id: str) -> dict[str, Any] | None:
        with self.handle.session_factory() as session:
            row = session.execute(
                select(HostArtifactModel).where(
                    HostArtifactModel.host_artifact_id == host_artifact_id
                )
            ).scalar_one_or_none()
            if row is None:
                return None
            return json.loads(row.payload)

    # ---- plans / approvals ------------------------------------------------
    def save_plan(self, plan: IntegrationPlan) -> None:
        with self.handle.session_factory() as session:
            session.add(
                IntegrationPlanModel(
                    id=_new_id("IPLROW"),
                    plan_id=plan.plan_id,
                    host_installation=plan.host_installation,
                    host_surface=plan.host_surface,
                    scope=plan.scope,
                    adapter_id=plan.adapter_id,
                    payload=json.dumps(plan.to_dict(), default=str),
                    immutable=True,
                    created_at=_now(),
                )
            )
            session.commit()
            for conflict in plan.conflicts:
                session.add(
                    IntegrationConflictModel(
                        id=_new_id("IC"),
                        plan_id=plan.plan_id,
                        conflict_type=conflict["type"],
                        path=conflict.get("path", ""),
                        resolution=conflict.get("resolution", "USER_DECISION"),
                        message=conflict.get("message", ""),
                    )
                )
            session.commit()

    def get_plan(self, plan_id: str) -> IntegrationPlan | None:
        with self.handle.session_factory() as session:
            row = session.execute(
                select(IntegrationPlanModel).where(
                    IntegrationPlanModel.plan_id == plan_id
                )
            ).scalar_one_or_none()
            if row is None:
                return None
            plan = IntegrationPlan(**json.loads(row.payload))
            plan.immutable = True
            return plan

    def save_approval(self, *, approval_id: str, plan_id: str, scope: str, decision: str, reason: str) -> None:
        with self.handle.session_factory() as session:
            session.add(
                IntegrationApprovalModel(
                    id=_new_id("IA"),
                    approval_id=approval_id,
                    plan_id=plan_id,
                    scope=scope,
                    decision=decision,
                    reason=reason,
                    created_at=_now(),
                )
            )
            session.commit()

    def get_approval(self, approval_id: str) -> dict[str, Any] | None:
        with self.handle.session_factory() as session:
            row = session.execute(
                select(IntegrationApprovalModel).where(
                    IntegrationApprovalModel.approval_id == approval_id
                )
            ).scalar_one_or_none()
            if row is None:
                return None
            return {
                "approval_id": row.approval_id,
                "plan_id": row.plan_id,
                "scope": row.scope,
                "decision": row.decision,
                "reason": row.reason,
            }

    # ---- installed integrations -------------------------------------------
    def save_integration(
        self,
        lock: IntegrationLock,
        *,
        files: list[dict[str, Any]],
        blocks: list[dict[str, Any]],
        backup: dict[str, Any] | None,
        conflicts: list[dict[str, Any]],
        plan_id: str = "",
    ) -> None:
        with self.handle.session_factory() as session:
            existing = session.execute(
                select(InstalledIntegrationModel).where(
                    InstalledIntegrationModel.integration_id == lock.integration_id
                )
            ).scalar_one_or_none()
            if existing is not None:
                return
            session.add(
                InstalledIntegrationModel(
                    id=_new_id("II"),
                    integration_id=lock.integration_id,
                    host_product=lock.host_product,
                    host_surface=lock.host_surface,
                    host_version=lock.host_version,
                    adapter_id=lock.adapter_id,
                    adapter_version=lock.adapter_version,
                    scope=lock.scope,
                    canonical_skill_release=lock.canonical_skill_release,
                    host_artifact_id=lock.host_artifact_id,
                    plan_id=plan_id or None,
                    mcp_server_version=lock.mcp_server_version,
                    mcp_protocol_versions=json.dumps(lock.mcp_protocol_versions),
                    configuration_hashes=json.dumps(lock.configuration_hashes),
                    backup_refs=json.dumps(lock.backup_refs),
                    capability_mapping=json.dumps(lock.capability_mapping),
                    approved_operations=json.dumps(lock.approved_operations),
                    installed_at=_now(),
                    verification_result=lock.verification_result,
                )
            )
            session.commit()
            for file_entry in files:
                session.add(
                    IntegrationFileModel(
                        id=_new_id("IF"),
                        integration_id=lock.integration_id,
                        path=file_entry["path"],
                        sha256=file_entry["sha256"],
                        kind=file_entry.get("kind", "create"),
                    )
                )
            for block in blocks:
                session.add(
                    IntegrationManagedBlockModel(
                        id=_new_id("IMB"),
                        integration_id=lock.integration_id,
                        path=block["path"],
                        block_id=block["block_id"],
                        block_hash=block["block_hash"],
                    )
                )
            if backup is not None:
                session.add(
                    IntegrationBackupModel(
                        id=_new_id("IBK"),
                        backup_id=backup["backup_id"],
                        integration_id=lock.integration_id,
                        backup_dir=backup["dir"],
                        entries=json.dumps(backup.get("entries", []), default=str),
                        created_at=_now(),
                    )
                )
            session.commit()

    def get_integration(self, host_product: str, host_surface: str, scope: str) -> dict[str, Any] | None:
        with self.handle.session_factory() as session:
            row = session.execute(
                select(InstalledIntegrationModel)
                .where(
                    InstalledIntegrationModel.host_product == host_product,
                    InstalledIntegrationModel.host_surface == host_surface,
                    InstalledIntegrationModel.scope == scope,
                )
                .order_by(InstalledIntegrationModel.installed_at.desc())
            ).scalars().first()
            if row is None:
                return None
            return self._integration_dict(session, row)

    def list_integrations(self, host_product: str = "") -> list[dict[str, Any]]:
        with self.handle.session_factory() as session:
            query = select(InstalledIntegrationModel)
            if host_product:
                query = query.where(InstalledIntegrationModel.host_product == host_product)
            query = query.order_by(InstalledIntegrationModel.installed_at.desc())
            rows = session.execute(query).scalars().all()
            return [self._integration_dict(session, row) for row in rows]

    def _integration_dict(self, session: Any, row: Any) -> dict[str, Any]:
        files = session.execute(
            select(IntegrationFileModel).where(
                IntegrationFileModel.integration_id == row.integration_id
            )
        ).scalars().all()
        blocks = session.execute(
            select(IntegrationManagedBlockModel).where(
                IntegrationManagedBlockModel.integration_id == row.integration_id
            )
        ).scalars().all()
        return {
            "integration_id": row.integration_id,
            "host_product": row.host_product,
            "host_surface": row.host_surface,
            "host_version": row.host_version,
            "adapter_id": row.adapter_id,
            "adapter_version": row.adapter_version,
            "scope": row.scope,
            "canonical_skill_release": row.canonical_skill_release,
            "host_artifact_id": row.host_artifact_id,
            "plan_id": row.plan_id,
            "mcp_protocol_versions": json.loads(row.mcp_protocol_versions),
            "configuration_hashes": json.loads(row.configuration_hashes),
            "backup_refs": json.loads(row.backup_refs),
            "capability_mapping": json.loads(row.capability_mapping),
            "approved_operations": json.loads(row.approved_operations),
            "installed_at": row.installed_at.isoformat(),
            "verified_at": row.verified_at.isoformat() if row.verified_at else "",
            "verification_result": row.verification_result,
            "files": [{"path": f.path, "sha256": f.sha256, "kind": f.kind} for f in files],
            "managed_blocks": [
                {"path": b.path, "block_id": b.block_id, "block_hash": b.block_hash}
                for b in blocks
            ],
        }

    def delete_integration(self, integration_id: str) -> None:
        with self.handle.session_factory() as session:
            row = session.execute(
                select(InstalledIntegrationModel).where(
                    InstalledIntegrationModel.integration_id == integration_id
                )
            ).scalar_one_or_none()
            if row is not None:
                session.delete(row)
                session.commit()

    # ---- verification ------------------------------------------------------
    def save_verification(
        self,
        *,
        verification_id: str,
        integration_id: str,
        overall: str,
        real_host: bool,
        results: list[dict[str, Any]],
    ) -> None:
        with self.handle.session_factory() as session:
            session.add(
                IntegrationVerificationRunModel(
                    id=_new_id("IVR"),
                    verification_id=verification_id,
                    integration_id=integration_id,
                    overall=overall,
                    real_host=real_host,
                    created_at=_now(),
                )
            )
            session.commit()
            for result in results:
                session.add(
                    IntegrationVerificationResultModel(
                        id=_new_id("IVS"),
                        verification_id=verification_id,
                        check_id=result["check_id"],
                        status=result["status"],
                        message=result["message"],
                    )
                )
            session.commit()

    def list_verifications(self, integration_id: str) -> list[dict[str, Any]]:
        with self.handle.session_factory() as session:
            rows = session.execute(
                select(IntegrationVerificationRunModel)
                .where(IntegrationVerificationRunModel.integration_id == integration_id)
                .order_by(IntegrationVerificationRunModel.created_at.desc())
            ).scalars().all()
            return [
                {
                    "verification_id": row.verification_id,
                    "overall": row.overall,
                    "real_host": row.real_host,
                    "created_at": row.created_at.isoformat(),
                }
                for row in rows
            ]

    # ---- upgrade / uninstall / eval ---------------------------------------
    def save_upgrade(self, *, integration_id: str, from_version: str, to_version: str, payload: dict[str, Any]) -> None:
        with self.handle.session_factory() as session:
            session.add(
                IntegrationUpgradeModel(
                    id=_new_id("IUP"),
                    upgrade_id=_new_id("UPG"),
                    integration_id=integration_id,
                    from_version=from_version,
                    to_version=to_version,
                    payload=json.dumps(payload, default=str),
                    created_at=_now(),
                )
            )
            session.commit()

    def save_uninstall(self, *, integration_id: str, removed_files: list[str], removed_blocks: list[str]) -> None:
        with self.handle.session_factory() as session:
            session.add(
                IntegrationUninstallModel(
                    id=_new_id("IUN"),
                    uninstall_id=_new_id("UNI"),
                    integration_id=integration_id,
                    removed_files=json.dumps(removed_files),
                    removed_blocks=json.dumps(removed_blocks),
                    created_at=_now(),
                )
            )
            session.commit()

    def save_host_eval(self, *, eval_run_id: str, host_id: str, surface_id: str, eval_type: str, payload: dict[str, Any], metrics: list[dict[str, Any]]) -> None:
        with self.handle.session_factory() as session:
            session.add(
                HostEvalRunModel(
                    id=_new_id("HER"),
                    eval_run_id=eval_run_id,
                    host_id=host_id,
                    surface_id=surface_id,
                    eval_type=eval_type,
                    payload=json.dumps(payload, default=str),
                    created_at=_now(),
                )
            )
            for metric in metrics:
                session.add(
                    HostEvalResultModel(
                        id=_new_id("HES"),
                        eval_run_id=eval_run_id,
                        metric_id=metric["metric_id"],
                        value=metric["value"],
                        baseline=metric.get("baseline"),
                        detail=json.dumps(metric.get("detail", {}), default=str),
                    )
                )
            session.commit()
