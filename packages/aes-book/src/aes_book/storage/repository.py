"""Persistence operations for source governance over a StorageHandle."""

from __future__ import annotations

import hashlib
import json
import uuid
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from sqlalchemy import select, update

from aes_book.model import (
    ChangeKind,
    DiffChange,
    DiffSummary,
    ExternalReference,
    FileManifestEntry,
    LicenseManifest,
    SnapshotStatus,
    SnapshotMetadata,
    SourceDefinition,
    SourceKind,
    SourceStatus,
    SyncRunStatus,
)
from aes_book.storage.models import (
    ActiveSnapshotPointerModel,
    ExternalReferenceModel,
    LicenseManifestModel,
    SourceDefinitionModel,
    SourceDiffChangeModel,
    SourceDiffModel,
    SourceFileModel,
    SourceSnapshotModel,
    SourceSyncRunModel,
)
from aes_core.errors import ErrorCode, SnapshotError
from aes_storage.engine import StorageHandle


def _now() -> datetime:
    return datetime.now().astimezone().replace(tzinfo=None)


def _dumps(data: Any) -> str:
    return json.dumps(data, ensure_ascii=False, sort_keys=True)


def _loads(value: str | None, default: Any) -> Any:
    if not value:
        return default
    try:
        return json.loads(value)
    except json.JSONDecodeError:
        return default


def _snapshot_id(source_id: str, commit_sha: str) -> str:
    return f"{source_id}:{commit_sha}"


def _file_row_id(snapshot_id: str, rel_path: str) -> str:
    digest = hashlib.sha1(rel_path.encode("utf-8")).hexdigest()
    return f"{snapshot_id}:{digest}"


def _definition_from_model(row: SourceDefinitionModel) -> SourceDefinition:
    return SourceDefinition(
        source_id=row.id,
        kind=SourceKind(row.kind),
        name=row.name,
        repository_url=row.repository_url,
        default_branch=row.default_branch,
        pinned_branch=row.pinned_branch,
        pinned_commit=row.pinned_commit,
        canonical_language=row.canonical_language,
        canonical_path=row.canonical_path,
        config=_loads(row.config, {}),
        status=SourceStatus(row.status),
        last_error=_loads(row.last_error, None),
    )


def _snapshot_from_model(row: SourceSnapshotModel) -> SnapshotMetadata:
    return SnapshotMetadata(
        snapshot_id=row.id,
        source_id=row.source_id,
        repository_url=row.repository_url,
        branch=row.branch,
        commit_sha=row.commit_sha,
        sync_time=row.sync_time,
        canonical_language=row.canonical_language,
        canonical_path=row.canonical_path,
        license_id=row.license_id,
        license_review_required=row.license_review_required,
        file_count=row.file_count,
        chapter_count=row.chapter_count,
        experiment_count=row.experiment_count,
        external_repository_count=row.external_repository_count,
        content_hash=row.content_hash,
        manifest_hash=row.manifest_hash,
        status=SnapshotStatus(row.status),
        status_file_path=row.status_file_path,
        status_file_hash=row.status_file_hash,
        parser_version=row.parser_version,
        meta=_loads(row.meta, {}),
        created_at=row.created_at,
        activated_at=row.activated_at,
    )


def _file_from_model(row: SourceFileModel) -> FileManifestEntry:
    from aes_book.model import FileType

    return FileManifestEntry(
        rel_path=row.rel_path,
        size=row.size,
        sha256=row.sha256,
        file_type=FileType(row.file_type),
        is_canonical=row.is_canonical,
        is_translation=row.is_translation,
    )


def _license_from_model(row: LicenseManifestModel) -> LicenseManifest:
    from aes_book.model import LicenseDetectionMethod, LicenseReviewStatus

    return LicenseManifest(
        license_id=row.license_id,
        license_file_path=row.license_file_path,
        detection_method=LicenseDetectionMethod(row.detection_method),
        confidence=row.confidence,
        allow_local_clone=row.allow_local_clone,
        allow_redistribution=row.allow_redistribution,
        allow_packaging=row.allow_packaging,
        requires_review=row.requires_review,
        review_status=LicenseReviewStatus(row.review_status),
        detected_at=row.detected_at,
    )


def _external_from_model(row: ExternalReferenceModel) -> ExternalReference:
    from aes_book.model import ExternalReferenceStatus, ExternalReferenceType

    return ExternalReference(
        repository_url=row.repository_url,
        referenced_by=row.referenced_by,
        reference_type=ExternalReferenceType(row.reference_type),
        commit_sha=row.commit_sha,
        branch=row.branch,
        license_id=row.license_id,
        status=ExternalReferenceStatus(row.status),
        license_review_required=row.license_review_required,
    )


@dataclass(frozen=True)
class ActivePointer:
    source_id: str
    snapshot_id: str
    previous_snapshot_id: str | None
    activated_at: datetime
    activated_by: str


class SourceRepository:
    """All S2 persistence goes through this repository."""

    def __init__(self, handle: StorageHandle) -> None:
        self.handle = handle

    # ---- definitions ----
    def upsert_definition(self, definition: SourceDefinition) -> None:
        now = _now()
        with self.handle.session() as session:
            row = session.get(SourceDefinitionModel, definition.source_id)
            if row is None:
                session.add(
                    SourceDefinitionModel(
                        id=definition.source_id,
                        kind=definition.kind.value,
                        name=definition.name,
                        repository_url=definition.repository_url,
                        default_branch=definition.default_branch,
                        pinned_branch=definition.pinned_branch,
                        pinned_commit=definition.pinned_commit,
                        canonical_language=definition.canonical_language,
                        canonical_path=definition.canonical_path,
                        status=definition.status.value,
                        config=_dumps(definition.config),
                        last_error=_dumps(definition.last_error) if definition.last_error else None,
                        discovered_at=now,
                        configured_at=now,
                        created_at=now,
                        updated_at=now,
                    )
                )
            else:
                row.kind = definition.kind.value
                row.name = definition.name
                row.repository_url = definition.repository_url
                row.default_branch = definition.default_branch
                row.pinned_branch = definition.pinned_branch
                row.pinned_commit = definition.pinned_commit
                row.canonical_language = definition.canonical_language
                row.canonical_path = definition.canonical_path
                row.config = _dumps(definition.config)
                row.status = definition.status.value
                row.updated_at = now

    def get_definition(self, source_id: str) -> SourceDefinition | None:
        with self.handle.session() as session:
            row = session.get(SourceDefinitionModel, source_id)
            return _definition_from_model(row) if row else None

    def list_definitions(self) -> list[SourceDefinition]:
        with self.handle.session() as session:
            rows = session.scalars(select(SourceDefinitionModel).order_by(SourceDefinitionModel.id)).all()
            return [_definition_from_model(row) for row in rows]

    def update_definition_status(
        self,
        source_id: str,
        status: SourceStatus,
        *,
        error: dict[str, Any] | None = None,
    ) -> None:
        with self.handle.session() as session:
            row = session.get(SourceDefinitionModel, source_id)
            if row is None:
                raise SnapshotError(ErrorCode.SOURCE_INVALID, f"unknown source definition {source_id!r}")
            row.status = status.value
            row.last_error = _dumps(error) if error else None
            row.updated_at = _now()

    # ---- snapshots ----
    def get_snapshot(self, snapshot_id: str) -> SnapshotMetadata | None:
        with self.handle.session() as session:
            row = session.get(SourceSnapshotModel, snapshot_id)
            return _snapshot_from_model(row) if row else None

    def get_snapshot_by_commit(self, source_id: str, commit_sha: str) -> SnapshotMetadata | None:
        with self.handle.session() as session:
            row = session.scalar(
                select(SourceSnapshotModel).where(
                    SourceSnapshotModel.source_id == source_id,
                    SourceSnapshotModel.commit_sha == commit_sha,
                )
            )
            return _snapshot_from_model(row) if row else None

    def list_snapshots(self, source_id: str) -> list[SnapshotMetadata]:
        with self.handle.session() as session:
            rows = session.scalars(
                select(SourceSnapshotModel)
                .where(SourceSnapshotModel.source_id == source_id)
                .order_by(SourceSnapshotModel.created_at)
            ).all()
            return [_snapshot_from_model(row) for row in rows]

    def snapshot_files(self, snapshot_id: str) -> list[FileManifestEntry]:
        with self.handle.session() as session:
            rows = session.scalars(
                select(SourceFileModel)
                .where(SourceFileModel.snapshot_id == snapshot_id)
                .order_by(SourceFileModel.rel_path)
            ).all()
            return [_file_from_model(row) for row in rows]

    def create_snapshot(
        self,
        metadata: SnapshotMetadata,
        files: list[FileManifestEntry],
        license_manifest: LicenseManifest,
        external_refs: list[ExternalReference],
    ) -> None:
        """Create snapshot + files + license + external references in one transaction."""
        with self.handle.session() as session:
            existing = session.get(SourceSnapshotModel, metadata.snapshot_id)
            if existing is not None:
                raise SnapshotError(
                    ErrorCode.SNAPSHOT_EXISTS,
                    f"snapshot {metadata.snapshot_id} already exists and is immutable",
                )
            now = metadata.created_at
            session.add(
                SourceSnapshotModel(
                    id=metadata.snapshot_id,
                    source_id=metadata.source_id,
                    commit_sha=metadata.commit_sha,
                    branch=metadata.branch,
                    repository_url=metadata.repository_url,
                    sync_time=metadata.sync_time,
                    canonical_language=metadata.canonical_language,
                    canonical_path=metadata.canonical_path,
                    license_id=metadata.license_id,
                    license_review_required=metadata.license_review_required,
                    file_count=metadata.file_count,
                    chapter_count=metadata.chapter_count,
                    experiment_count=metadata.experiment_count,
                    external_repository_count=metadata.external_repository_count,
                    content_hash=metadata.content_hash,
                    manifest_hash=metadata.manifest_hash,
                    status=metadata.status.value,
                    status_file_path=metadata.status_file_path,
                    status_file_hash=metadata.status_file_hash,
                    parser_version=metadata.parser_version,
                    meta=_dumps(metadata.meta),
                    created_at=now,
                    activated_at=metadata.activated_at,
                )
            )
            session.flush()
            for entry in files:
                session.add(
                    SourceFileModel(
                        id=_file_row_id(metadata.snapshot_id, entry.rel_path),
                        snapshot_id=metadata.snapshot_id,
                        rel_path=entry.rel_path,
                        file_type=entry.file_type.value,
                        size=entry.size,
                        sha256=entry.sha256,
                        is_canonical=entry.is_canonical,
                        is_translation=entry.is_translation,
                    )
                )
            session.add(
                LicenseManifestModel(
                    id=f"lic:{metadata.source_id}:{metadata.commit_sha}",
                    source_id=metadata.source_id,
                    external_reference_id=None,
                    repository_url=metadata.repository_url,
                    commit_sha=metadata.commit_sha,
                    license_id=license_manifest.license_id,
                    license_file_path=license_manifest.license_file_path,
                    detection_method=license_manifest.detection_method.value,
                    confidence=license_manifest.confidence,
                    allow_local_clone=license_manifest.allow_local_clone,
                    allow_redistribution=license_manifest.allow_redistribution,
                    allow_packaging=license_manifest.allow_packaging,
                    requires_review=license_manifest.requires_review,
                    review_status=license_manifest.review_status.value,
                    detected_at=license_manifest.detected_at or now,
                )
            )
            for ref in external_refs:
                ref_id = f"ext:{metadata.snapshot_id}:{hashlib.sha1(ref.repository_url.encode()).hexdigest()[:16]}"
                session.add(
                    ExternalReferenceModel(
                        id=ref_id,
                        source_id=metadata.source_id,
                        snapshot_id=metadata.snapshot_id,
                        repository_url=ref.repository_url,
                        referenced_by=ref.referenced_by,
                        reference_type=ref.reference_type.value,
                        commit_sha=ref.commit_sha,
                        branch=ref.branch,
                        license_id=ref.license_id,
                        license_review_required=ref.license_review_required,
                        status=ref.status.value,
                        discovered_at=now,
                    )
                )

    def delete_snapshot_rows(self, snapshot_id: str) -> None:
        """Compensating cleanup for a snapshot whose rows were just written."""
        with self.handle.session() as session:
            row = session.get(SourceSnapshotModel, snapshot_id)
            if row is not None:
                session.delete(row)

    # ---- sync runs ----
    def start_sync_run(self, source_id: str, operation: str = "sync", meta: dict[str, Any] | None = None) -> str:
        run_id = uuid.uuid4().hex
        with self.handle.session() as session:
            session.add(
                SourceSyncRunModel(
                    id=run_id,
                    source_id=source_id,
                    operation=operation,
                    status=SyncRunStatus.RUNNING.value,
                    started_at=_now(),
                    meta=_dumps(meta or {}),
                    created_at=_now(),
                )
            )
        return run_id

    def finish_sync_run(
        self,
        run_id: str,
        status: SyncRunStatus,
        *,
        from_commit: str | None = None,
        to_commit: str | None = None,
        snapshot_id: str | None = None,
        error: dict[str, Any] | None = None,
    ) -> None:
        with self.handle.session() as session:
            row = session.get(SourceSyncRunModel, run_id)
            if row is None:
                return
            row.status = status.value
            row.finished_at = _now()
            row.from_commit = from_commit
            row.to_commit = to_commit
            row.result_snapshot_id = snapshot_id
            row.error = _dumps(error) if error else None

    def latest_sync_run(self, source_id: str) -> SourceSyncRunModel | None:
        with self.handle.session() as session:
            return session.scalar(
                select(SourceSyncRunModel)
                .where(SourceSyncRunModel.source_id == source_id)
                .order_by(SourceSyncRunModel.started_at.desc())
            )

    # ---- license ----
    def license_for_source_commit(self, source_id: str, commit_sha: str) -> LicenseManifest | None:
        with self.handle.session() as session:
            row = session.scalar(
                select(LicenseManifestModel).where(
                    LicenseManifestModel.source_id == source_id,
                    LicenseManifestModel.commit_sha == commit_sha,
                )
            )
            return _license_from_model(row) if row else None

    # ---- external references ----
    def external_references(self, snapshot_id: str) -> list[ExternalReference]:
        with self.handle.session() as session:
            rows = session.scalars(
                select(ExternalReferenceModel)
                .where(ExternalReferenceModel.snapshot_id == snapshot_id)
                .order_by(ExternalReferenceModel.repository_url)
            ).all()
            return [_external_from_model(row) for row in rows]

    def register_external_reference(
        self,
        source_id: str,
        snapshot_id: str,
        ref: ExternalReference,
    ) -> None:
        with self.handle.session() as session:
            ref_id = f"ext:{snapshot_id}:{hashlib.sha1(ref.repository_url.encode()).hexdigest()[:16]}"
            if session.get(ExternalReferenceModel, ref_id) is None:
                session.add(
                    ExternalReferenceModel(
                        id=ref_id,
                        source_id=source_id,
                        snapshot_id=snapshot_id,
                        repository_url=ref.repository_url,
                        referenced_by=ref.referenced_by,
                        reference_type=ref.reference_type.value,
                        commit_sha=ref.commit_sha,
                        branch=ref.branch,
                        license_id=ref.license_id,
                        license_review_required=ref.license_review_required,
                        status=ref.status.value,
                        discovered_at=_now(),
                    )
                )

    # ---- active pointer ----
    def get_active(self, source_id: str) -> ActivePointer | None:
        with self.handle.session() as session:
            row = session.get(ActiveSnapshotPointerModel, source_id)
            if row is None:
                return None
            return ActivePointer(
                source_id=row.source_id,
                snapshot_id=row.snapshot_id,
                previous_snapshot_id=row.previous_snapshot_id,
                activated_at=row.activated_at,
                activated_by=row.activated_by,
            )

    def set_active_pointer(
        self,
        source_id: str,
        snapshot_id: str,
        *,
        activated_by: str,
        previous_snapshot_id: str | None = None,
    ) -> None:
        """Set the active pointer and swap READY/SUPERSEDED statuses atomically."""
        with self.handle.session() as session:
            pointer = session.get(ActiveSnapshotPointerModel, source_id)
            if pointer is None:
                pointer = ActiveSnapshotPointerModel(
                    source_id=source_id,
                    snapshot_id=snapshot_id,
                    activated_at=_now(),
                    previous_snapshot_id=previous_snapshot_id,
                    activated_by=activated_by,
                    version=1,
                )
                session.add(pointer)
            else:
                pointer.snapshot_id = snapshot_id
                pointer.previous_snapshot_id = previous_snapshot_id
                pointer.activated_at = _now()
                pointer.activated_by = activated_by
                pointer.version += 1

            def _set_status(snapshot: str | None, status: str) -> None:
                if snapshot is None:
                    return
                session.execute(
                    update(SourceSnapshotModel)
                    .where(SourceSnapshotModel.id == snapshot)
                    .values(status=status, activated_at=_now() if status == "READY" else None)
                )

            _set_status(snapshot_id, "READY")
            if previous_snapshot_id and previous_snapshot_id != snapshot_id:
                _set_status(previous_snapshot_id, "SUPERSEDED")

    def rollback_pointer(self, source_id: str) -> ActivePointer | None:
        """Move the active pointer back to the previous snapshot; returns new pointer."""
        with self.handle.session() as session:
            pointer = session.get(ActiveSnapshotPointerModel, source_id)
            if pointer is None or pointer.previous_snapshot_id is None:
                return None
            previous = pointer.previous_snapshot_id
            old_active = pointer.snapshot_id
            pointer.snapshot_id = previous
            pointer.previous_snapshot_id = old_active
            pointer.activated_at = _now()
            pointer.activated_by = "rollback"
            pointer.version += 1
            session.execute(
                update(SourceSnapshotModel)
                .where(SourceSnapshotModel.id == old_active)
                .values(status="SUPERSEDED", activated_at=None)
            )
            session.execute(
                update(SourceSnapshotModel)
                .where(SourceSnapshotModel.id == previous)
                .values(status="READY", activated_at=_now())
            )
            return ActivePointer(
                source_id=pointer.source_id,
                snapshot_id=pointer.snapshot_id,
                previous_snapshot_id=pointer.previous_snapshot_id,
                activated_at=pointer.activated_at,
                activated_by=pointer.activated_by,
            )

    # ---- diffs ----
    def create_diff(
        self,
        source_id: str,
        *,
        from_snapshot: SnapshotMetadata | None,
        to_snapshot: SnapshotMetadata,
        summary: DiffSummary,
        changes: list[DiffChange],
    ) -> None:
        diff_id = f"diff:{to_snapshot.snapshot_id}"
        with self.handle.session() as session:
            existing = session.get(SourceDiffModel, diff_id)
            if existing is not None:
                return
            session.add(
                SourceDiffModel(
                    id=diff_id,
                    source_id=source_id,
                    from_snapshot_id=from_snapshot.snapshot_id if from_snapshot else None,
                    to_snapshot_id=to_snapshot.snapshot_id,
                    from_commit=from_snapshot.commit_sha if from_snapshot else None,
                    to_commit=to_snapshot.commit_sha,
                    summary=_dumps(summary.to_dict()),
                    license_changed=summary.license_changed,
                    status_file_changed=summary.status_file_changed,
                    external_references_changed=summary.external_references_changed,
                    created_at=_now(),
                )
            )
            session.flush()
            for index, change in enumerate(changes):
                session.add(
                    SourceDiffChangeModel(
                        id=f"{diff_id}:{index}",
                        diff_id=diff_id,
                        change_kind=change.change_kind.value,
                        rel_path=change.rel_path,
                        from_rel_path=change.from_rel_path,
                        from_sha=change.from_sha,
                        to_sha=change.to_sha,
                        content_hash_changed=change.from_sha != change.to_sha,
                    )
                )

    def diff_for_snapshot(self, to_snapshot_id: str) -> tuple[DiffSummary, list[DiffChange]] | None:
        diff_id = f"diff:{to_snapshot_id}"
        with self.handle.session() as session:
            row = session.get(SourceDiffModel, diff_id)
            if row is None:
                return None
            summary = DiffSummary.from_dict(_loads(row.summary, {}))
            change_rows = session.scalars(
                select(SourceDiffChangeModel)
                .where(SourceDiffChangeModel.diff_id == diff_id)
                .order_by(SourceDiffChangeModel.rel_path)
            ).all()
            changes = [
                DiffChange(
                    change_kind=ChangeKind(crow.change_kind),
                    rel_path=crow.rel_path,
                    from_rel_path=crow.from_rel_path,
                    from_sha=crow.from_sha,
                    to_sha=crow.to_sha,
                )
                for crow in change_rows
            ]
            return summary, changes
