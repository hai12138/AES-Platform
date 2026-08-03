"""ProductRepository: persistence for S13 product runtime records."""

from __future__ import annotations

import json
import uuid
from datetime import datetime
from typing import Any

from aes_storage.engine import StorageHandle
from sqlalchemy import select

from aes_api.storage.models import (
    BackupRecordModel,
    ProductDiagnosticModel,
    ProductHealthCheckModel,
    ProductInstallationModel,
    ProductOperationModel,
    ProductSettingModel,
    ProductSetupRunModel,
    ReleaseManifestModel,
    RestoreRunModel,
    SecretReferenceModel,
    SecurityEventModel,
    SupportBundleModel,
    UninstallRunModel,
    UpdateChannelModel,
    UpdateCheckModel,
    UpdatePlanModel,
    UpdateRollbackModel,
    UpdateRunModel,
    WebSessionModel,
)


def _now() -> datetime:
    return datetime.now().astimezone().replace(tzinfo=None)


def _new_id(prefix: str) -> str:
    return f"{prefix}-" + uuid.uuid4().hex[:12].upper()


class ProductRepository:
    def __init__(self, handle: StorageHandle) -> None:
        self.handle = handle

    def save_backup_record(self, record: dict[str, Any]) -> None:
        with self.handle.session_factory() as session:
            session.add(
                BackupRecordModel(
                    id=_new_id("BKR"),
                    backup_id=record["backup_id"],
                    product_version=record["product_version"],
                    schema_version=int(record["schema_version"]),
                    status=record["status"],
                    payload=json.dumps(record, ensure_ascii=False, default=str),
                    immutable=True,
                    created_at=_now(),
                )
            )
            session.commit()

    def save_restore_run(self, run: dict[str, Any]) -> None:
        with self.handle.session_factory() as session:
            session.add(
                RestoreRunModel(
                    id=_new_id("RST"),
                    restore_id=run["restore_id"],
                    backup_id=run["backup_id"],
                    status=run["status"],
                    payload=json.dumps(run, ensure_ascii=False, default=str),
                    immutable=True,
                    created_at=_now(),
                )
            )
            session.commit()

    def save_update_plan(self, plan: dict[str, Any]) -> None:
        with self.handle.session_factory() as session:
            session.add(
                UpdatePlanModel(
                    id=_new_id("UPL"),
                    update_plan_id=plan["update_plan_id"],
                    current_version=plan["current_version"],
                    target_version=plan["target_version"],
                    payload=json.dumps(plan, ensure_ascii=False, default=str),
                    immutable=True,
                    created_at=_now(),
                )
            )
            session.commit()

    def save_update_run(self, run: dict[str, Any]) -> None:
        with self.handle.session_factory() as session:
            session.add(
                UpdateRunModel(
                    id=_new_id("UPR"),
                    update_run_id=run["update_run_id"],
                    update_plan_id=run["update_plan_id"],
                    status=run["status"],
                    payload=json.dumps(run, ensure_ascii=False, default=str),
                    created_at=_now(),
                )
            )
            session.commit()

    def save_update_rollback(self, record: dict[str, Any]) -> None:
        with self.handle.session_factory() as session:
            session.add(
                UpdateRollbackModel(
                    id=_new_id("URB"),
                    update_rollback_id=record["update_rollback_id"],
                    backup_id=record.get("backup_id", ""),
                    status=record["status"],
                    payload=json.dumps(record, ensure_ascii=False, default=str),
                    created_at=_now(),
                )
            )
            session.commit()

    def save_update_channel(self, channel: str) -> None:
        with self.handle.session_factory() as session:
            existing = session.execute(
                select(UpdateChannelModel).where(UpdateChannelModel.channel == channel)
            ).scalar_one_or_none()
            if existing is None:
                session.add(
                    UpdateChannelModel(id=_new_id("UCH"), channel=channel, created_at=_now())
                )
                session.commit()

    def save_update_check(self, check: dict[str, Any]) -> None:
        with self.handle.session_factory() as session:
            session.add(
                UpdateCheckModel(
                    id=_new_id("UCK"),
                    check_id=check["check_id"],
                    status=check["status"],
                    payload=json.dumps(check, ensure_ascii=False, default=str),
                    created_at=_now(),
                )
            )
            session.commit()

    def save_setup_run(self, run: dict[str, Any]) -> None:
        with self.handle.session_factory() as session:
            session.add(
                ProductSetupRunModel(
                    id=_new_id("SET"),
                    setup_run_id=run["setup_run_id"],
                    mode=run["mode"],
                    status=run["status"],
                    payload=json.dumps(run.get("payload", {}), ensure_ascii=False, default=str),
                    created_at=_now(),
                )
            )
            session.commit()

    def save_health_check(self, check: dict[str, Any]) -> None:
        with self.handle.session_factory() as session:
            session.add(
                ProductHealthCheckModel(
                    id=_new_id("HCH"),
                    health_check_id=check["health_check_id"],
                    overall=check["overall"],
                    payload=json.dumps(check, ensure_ascii=False, default=str),
                    created_at=_now(),
                )
            )
            session.commit()

    def save_operation(self, operation: dict[str, Any]) -> None:
        with self.handle.session_factory() as session:
            existing = session.execute(
                select(ProductOperationModel).where(
                    ProductOperationModel.operation_id == operation["operation_id"]
                )
            ).scalar_one_or_none()
            if existing is None:
                session.add(
                    ProductOperationModel(
                        id=_new_id("OPM"),
                        operation_id=operation["operation_id"],
                        operation_type=operation["operation_type"],
                        status=operation["status"],
                        progress=float(operation.get("progress", 0)),
                        payload=json.dumps(operation, ensure_ascii=False, default=str),
                        created_at=_now(),
                        updated_at=_now(),
                    )
                )
            else:
                existing.status = operation["status"]
                existing.progress = float(operation.get("progress", existing.progress))
                existing.payload = json.dumps(operation, ensure_ascii=False, default=str)
                existing.updated_at = _now()
            session.commit()

    def save_installation(self, record: dict[str, Any]) -> None:
        with self.handle.session_factory() as session:
            session.add(
                ProductInstallationModel(
                    id=_new_id("INS"),
                    installation_id=record["installation_id"],
                    product_version=record["product_version"],
                    platform=record["platform"],
                    architecture=record["architecture"],
                    install_mode=record["install_mode"],
                    install_path=record["install_path"],
                    data_path=record["data_path"],
                    status=record.get("status", "INSTALLED"),
                    payload=json.dumps(record, ensure_ascii=False, default=str),
                    created_at=_now(),
                )
            )
            session.commit()

    def list_installations(self) -> list[dict[str, Any]]:
        with self.handle.session_factory() as session:
            rows = session.execute(
                select(ProductInstallationModel).order_by(ProductInstallationModel.created_at.desc())
            ).scalars().all()
            return [json.loads(row.payload) for row in rows]

    def save_uninstall(self, record: dict[str, Any]) -> None:
        with self.handle.session_factory() as session:
            session.add(
                UninstallRunModel(
                    id=_new_id("UNI"),
                    uninstall_run_id=record["uninstall_run_id"],
                    mode=record["mode"],
                    status=record["status"],
                    payload=json.dumps(record, ensure_ascii=False, default=str),
                    created_at=_now(),
                )
            )
            session.commit()

    def save_diagnostic(self, record: dict[str, Any]) -> None:
        with self.handle.session_factory() as session:
            session.add(
                ProductDiagnosticModel(
                    id=_new_id("DIA"),
                    diagnostic_id=record["diagnostic_id"],
                    overall=record["overall"],
                    payload=json.dumps(record, ensure_ascii=False, default=str),
                    created_at=_now(),
                )
            )
            session.commit()

    def save_support_bundle(self, record: dict[str, Any]) -> None:
        with self.handle.session_factory() as session:
            session.add(
                SupportBundleModel(
                    id=_new_id("SBU"),
                    bundle_id=record["bundle_id"],
                    status=record["status"],
                    payload=json.dumps(record, ensure_ascii=False, default=str),
                    created_at=_now(),
                )
            )
            session.commit()

    def save_security_event(self, record: dict[str, Any]) -> None:
        with self.handle.session_factory() as session:
            session.add(
                SecurityEventModel(
                    id=_new_id("SEC"),
                    event_id=record["event_id"],
                    event_type=record["event_type"],
                    severity=record["severity"],
                    payload=json.dumps(record.get("payload", {}), ensure_ascii=False, default=str),
                    created_at=_now(),
                )
            )
            session.commit()

    def save_release_manifest(self, manifest: dict[str, Any]) -> None:
        with self.handle.session_factory() as session:
            session.add(
                ReleaseManifestModel(
                    id=_new_id("REL"),
                    release_id=manifest["release_id"],
                    version=manifest["version"],
                    channel=manifest["channel"],
                    commit=manifest["commit"],
                    payload=json.dumps(manifest, ensure_ascii=False, default=str),
                    immutable=True,
                    created_at=_now(),
                )
            )
            session.commit()

    def save_web_session(self, *, token_hash: str, expires_at: datetime) -> None:
        with self.handle.session_factory() as session:
            session.add(
                WebSessionModel(
                    id=_new_id("WS"),
                    token_hash=token_hash,
                    expires_at=expires_at,
                    created_at=_now(),
                )
            )
            session.commit()

    def save_secret_reference(self, ref: dict[str, Any]) -> None:
        with self.handle.session_factory() as session:
            session.add(
                SecretReferenceModel(
                    id=_new_id("SER"),
                    ref=ref["ref"],
                    backend=ref["backend"],
                    key=ref["key"],
                    created_at=_now(),
                )
            )
            session.commit()

    def save_product_setting(self, key: str, value: str, source: str = "USER") -> None:
        with self.handle.session_factory() as session:
            existing = session.execute(
                select(ProductSettingModel).where(ProductSettingModel.key == key)
            ).scalar_one_or_none()
            if existing is None:
                session.add(
                    ProductSettingModel(
                        id=_new_id("SET"),
                        key=key,
                        value=value,
                        source=source,
                        updated_at=_now(),
                    )
                )
            else:
                existing.value = value
                existing.source = source
                existing.updated_at = _now()
            session.commit()

    def list_product_settings(self) -> list[dict[str, Any]]:
        with self.handle.session_factory() as session:
            rows = session.execute(select(ProductSettingModel)).scalars().all()
            return [
                {"key": row.key, "value": row.value, "source": row.source}
                for row in rows
            ]

    def list_operations(self) -> list[dict[str, Any]]:
        with self.handle.session_factory() as session:
            rows = session.execute(
                select(ProductOperationModel).order_by(ProductOperationModel.created_at.desc())
            ).scalars().all()
            return [json.loads(row.payload) for row in rows]
