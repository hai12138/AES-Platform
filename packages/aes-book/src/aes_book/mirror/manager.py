"""MirrorManager: orchestrates sync, snapshots, activation and rollback."""

from __future__ import annotations

import json
import os
import re
import shutil
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any

from aes_book.adapters import SourceAdapterRegistry, default_registry
from aes_book.diff.builder import build_source_diff
from aes_book.errors import (
    DiffError,
    LicenseReviewRequiredError,
    MirrorError,
    SnapshotError,
    SyncError,
)
from aes_book.license.detector import detect_source_license
from aes_book.mirror import layout, scan
from aes_book.model import (
    DiffChange,
    DiffSummary,
    ExternalReference,
    FileManifestEntry,
    LicenseManifest,
    SnapshotStatus,
    SnapshotMetadata,
    SourceDefinition,
    SourceStatus,
    SyncResult,
    SyncRunStatus,
)
from aes_book.policy.ai_agent_book import (
    BookSourcePolicy,
    count_experiments,
    discover_experiment_roots,
    discover_external_references,
    discover_status_file,
    parse_status_file_content,
)
from aes_book.storage.repository import ActivePointer, SourceRepository
from aes_book.util.git import GitRunner
from aes_book.util.locking import FileLock
from aes_core.errors import AesError, ErrorCode
from aes_core.fs import AtomicFileWriter

MAX_DOC_BYTES = 2 * 1024 * 1024
CHAPTER_FILE_RE = re.compile(r"^chapter\d+\.md$")


def _error_dict(exc: BaseException) -> dict[str, Any]:
    if isinstance(exc, AesError):
        return exc.to_dict()
    return {
        "error_code": "internal.error",
        "category": "internal",
        "message": str(exc),
        "exception": type(exc).__name__,
    }


class MirrorManager:
    def __init__(
        self,
        sources_root: Path,
        repository: SourceRepository,
        *,
        registry: SourceAdapterRegistry | None = None,
        runner: GitRunner | None = None,
        policy: BookSourcePolicy | None = None,
        auto_activate: bool = True,
    ) -> None:
        self.sources_root = Path(sources_root).expanduser().resolve()
        self.sources_root.mkdir(parents=True, exist_ok=True)
        self.repository = repository
        self.runner = runner
        self.registry = registry or default_registry(runner=self.runner)
        self.policy = policy or BookSourcePolicy()
        self.auto_activate = auto_activate

    # ------------------------------------------------------------ sync
    def sync(self, definition: SourceDefinition) -> SyncResult:
        layout.validate_source_id(definition.source_id)
        lock = FileLock(layout.lock_path(self.sources_root, definition.source_id))
        with lock:
            return self._sync_locked(definition)

    def _sync_locked(self, definition: SourceDefinition) -> SyncResult:
        self.repository.upsert_definition(definition)
        adapter = self.registry.require(definition.kind)
        adapter.validate_definition(definition)
        source_dir = layout.source_root(self.sources_root, definition.source_id)
        run_id = self.repository.start_sync_run(definition.source_id)
        staging = layout.staging_dir(source_dir, uuid.uuid4().hex)
        try:
            self._cleanup_staging(source_dir)
            fetched = adapter.fetch(
                definition,
                layout.mirrors_dir(source_dir),
                staging / "files",
            )

            existing = self.repository.get_snapshot_by_commit(
                definition.source_id, fetched.commit_sha
            )
            if existing is not None:
                self._require_verified_on_disk(existing)
                self.repository.finish_sync_run(
                    run_id,
                    SyncRunStatus.SUCCEEDED,
                    to_commit=fetched.commit_sha,
                    snapshot_id=existing.snapshot_id,
                )
                return SyncResult(
                    source_id=definition.source_id,
                    sync_run_id=run_id,
                    status=SyncRunStatus.SUCCEEDED,
                    snapshot=existing,
                    duplicate=True,
                    activated=False,
                )

            final_dir = layout.snapshot_dir(source_dir, fetched.commit_sha)
            if final_dir.exists():
                recovered = self._recover_interrupted_snapshot(definition, fetched, final_dir)
                self.repository.finish_sync_run(
                    run_id,
                    SyncRunStatus.SUCCEEDED,
                    to_commit=fetched.commit_sha,
                    snapshot_id=recovered.snapshot_id,
                )
                return SyncResult(
                    source_id=definition.source_id,
                    sync_run_id=run_id,
                    status=SyncRunStatus.SUCCEEDED,
                    snapshot=recovered,
                    duplicate=False,
                    activated=False,
                )

            snapshot, entries, license_manifest, external_refs = self._build_snapshot_metadata(
                definition, fetched.commit_sha, fetched.branch, staging
            )
            self._write_staging_metadata(staging, snapshot, entries, license_manifest, external_refs)
            if final_dir.exists():
                raise SnapshotError(
                    ErrorCode.SNAPSHOT_EXISTS,
                    f"snapshot directory {final_dir} already exists; immutable snapshots are never overwritten",
                )
            os.rename(staging, final_dir)
            try:
                self.repository.create_snapshot(
                    snapshot,
                    entries,
                    license_manifest,
                    external_refs,
                )
            except Exception:
                shutil.rmtree(final_dir, ignore_errors=True)
                raise

            previous = self.repository.get_active(definition.source_id)
            previous_snapshot = (
                self.repository.get_snapshot(previous.snapshot_id) if previous else None
            )
            if previous_snapshot is not None:
                self._store_diff(
                    definition.source_id,
                    previous_snapshot,
                    snapshot,
                    to_files=entries,
                    to_license=license_manifest,
                    to_external=external_refs,
                )

            activated = False
            if not license_manifest.requires_review and self.auto_activate:
                self._activate_pointer(
                    definition.source_id,
                    snapshot.snapshot_id,
                    activated_by="sync",
                    previous=previous.snapshot_id if previous else None,
                )
                activated = True

            status = (
                SourceStatus.READY
                if not license_manifest.requires_review
                else SourceStatus.REVIEW_REQUIRED
            )
            self.repository.update_definition_status(definition.source_id, status)
            self.repository.finish_sync_run(
                run_id,
                SyncRunStatus.SUCCEEDED,
                to_commit=snapshot.commit_sha,
                snapshot_id=snapshot.snapshot_id,
            )
            return SyncResult(
                source_id=definition.source_id,
                sync_run_id=run_id,
                status=SyncRunStatus.SUCCEEDED,
                snapshot=snapshot,
                duplicate=False,
                activated=activated,
            )
        except Exception as exc:  # noqa: BLE001 - structured error capture
            shutil.rmtree(staging, ignore_errors=True)
            error = _error_dict(exc)
            self.repository.finish_sync_run(
                run_id,
                SyncRunStatus.FAILED,
                error=error,
            )
            self.repository.update_definition_status(
                definition.source_id,
                SourceStatus.FAILED,
                error=error,
            )
            raise

    # ------------------------------------------------------------ build
    def _build_snapshot_metadata(
        self,
        definition: SourceDefinition,
        commit_sha: str,
        branch: str,
        staging: Path,
    ) -> tuple[SnapshotMetadata, list[FileManifestEntry], LicenseManifest, list[ExternalReference]]:
        files_dir = staging / "files"
        entries = scan.scan_snapshot_tree(files_dir, self.policy)
        license_manifest = detect_source_license(
            entries,
            files_dir,
            declared=definition.config.get("declared_license"),
        )
        status_file = discover_status_file(entries, self.policy)
        experiment_roots = discover_experiment_roots(entries, self.policy)
        experiment_count = count_experiments(entries, self.policy)

        file_content: dict[str, str] = {}
        for rel, _sha in self._status_and_doc_paths(entries):
            try:
                raw = (files_dir / rel).read_bytes()[:MAX_DOC_BYTES]
                file_content[rel] = raw.decode("utf-8", errors="replace")
            except OSError:
                continue
        external_refs = discover_external_references(file_content, self.policy)

        status_entries = []
        if status_file is not None and status_file[0] in file_content:
            status_entries = [
                entry.to_dict()
                for entry in parse_status_file_content(file_content[status_file[0]])
            ]

        chapter_count = sum(
            1
            for entry in entries
            if entry.is_canonical
            and CHAPTER_FILE_RE.match(Path(entry.rel_path).name)
        )
        translation_dirs = sorted(
            {entry.rel_path.split("/")[0] for entry in entries if entry.is_translation}
        )
        now = datetime.now().astimezone().replace(tzinfo=None)
        content_hash = scan.content_hash(entries)
        snapshot = SnapshotMetadata(
            snapshot_id=f"{definition.source_id}:{commit_sha}",
            source_id=definition.source_id,
            repository_url=definition.repository_url,
            branch=branch,
            commit_sha=commit_sha,
            sync_time=now,
            canonical_language=definition.canonical_language,
            canonical_path=definition.canonical_path,
            license_id=license_manifest.license_id,
            license_review_required=license_manifest.requires_review,
            file_count=len(entries),
            chapter_count=chapter_count,
            experiment_count=experiment_count,
            external_repository_count=len(external_refs),
            content_hash=content_hash,
            manifest_hash=scan.manifest_hash(entries),
            status=SnapshotStatus.READY,
            status_file_path=status_file[0] if status_file else None,
            status_file_hash=status_file[1] if status_file else None,
            parser_version="0.1.0",
            meta={
                "status_file_entries": status_entries,
                "experiment_roots": experiment_roots,
                "translation_directories": translation_dirs,
            },
            created_at=now,
        )
        return snapshot, entries, license_manifest, external_refs

    def _status_and_doc_paths(
        self, entries: list[FileManifestEntry]
    ) -> list[tuple[str, str]]:
        present = {entry.rel_path: entry.sha256 for entry in entries}
        paths = list(self.policy.status_file_candidates) + [
            doc for doc in self.policy.external_ref_documents
        ]
        result: list[tuple[str, str]] = []
        for path in paths:
            if path in present:
                result.append((path, present[path]))
        return result

    def _write_staging_metadata(
        self,
        staging: Path,
        snapshot: SnapshotMetadata,
        entries: list[FileManifestEntry],
        license_manifest: LicenseManifest,
        external_refs: list[ExternalReference],
    ) -> None:
        public_meta = snapshot.to_dict()
        payloads = {
            "snapshot.json": json.dumps(public_meta, ensure_ascii=False, sort_keys=True, indent=2),
            "manifest.json": json.dumps(
                {
                    "content_hash": snapshot.content_hash,
                    "manifest_hash": snapshot.manifest_hash,
                    "entries": [entry.to_dict() for entry in entries],
                },
                ensure_ascii=False,
                sort_keys=True,
                indent=2,
            ),
            "license.json": json.dumps(
                license_manifest.to_dict(), ensure_ascii=False, sort_keys=True, indent=2
            ),
            "external_references.json": json.dumps(
                [ref.to_dict() for ref in external_refs],
                ensure_ascii=False,
                sort_keys=True,
                indent=2,
            ),
        }
        for name, payload in payloads.items():
            with AtomicFileWriter(staging / name) as writer:
                writer.write(payload)

    # ------------------------------------------------------------ verify
    def _require_verified_on_disk(self, snapshot: SnapshotMetadata) -> None:
        source_dir = layout.source_root(self.sources_root, snapshot.source_id)
        final_dir = layout.snapshot_dir(source_dir, snapshot.commit_sha)
        if not final_dir.exists():
            raise SnapshotError(
                ErrorCode.SNAPSHOT_INTEGRITY,
                f"snapshot directory {final_dir} is missing for {snapshot.snapshot_id}",
            )
        entries = scan.scan_snapshot_tree(final_dir / "files", self.policy)
        if scan.content_hash(entries) != snapshot.content_hash:
            raise SnapshotError(
                ErrorCode.SNAPSHOT_INTEGRITY,
                f"snapshot {snapshot.snapshot_id} content hash mismatch (tampered or corrupted)",
            )

    def verify_snapshot(self, snapshot_id: str) -> bool:
        snapshot = self.repository.get_snapshot(snapshot_id)
        if snapshot is None:
            return False
        try:
            self._require_verified_on_disk(snapshot)
            return True
        except SnapshotError:
            return False

    def _recover_interrupted_snapshot(
        self,
        definition: SourceDefinition,
        fetched: Any,
        final_dir: Path,
    ) -> SnapshotMetadata:
        """Complete a snapshot whose directory exists but whose DB rows are missing."""
        try:
            snapshot_data = json.loads((final_dir / "snapshot.json").read_text(encoding="utf-8"))
            license_data = json.loads((final_dir / "license.json").read_text(encoding="utf-8"))
            ext_data = json.loads((final_dir / "external_references.json").read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise SnapshotError(
                ErrorCode.SNAPSHOT_INTEGRITY,
                f"interrupted snapshot {final_dir} has unreadable metadata; manual inspection required",
                cause=exc,
            ) from exc
        entries = scan.scan_snapshot_tree(final_dir / "files", self.policy)
        if scan.content_hash(entries) != snapshot_data.get("content_hash"):
            raise SnapshotError(
                ErrorCode.SNAPSHOT_INTEGRITY,
                f"interrupted snapshot {final_dir} failed integrity verification; manual inspection required",
            )
        snapshot = SnapshotMetadata.from_dict(snapshot_data)
        license_manifest = LicenseManifest.from_dict(license_data)
        external_refs = [ExternalReference.from_dict(item) for item in ext_data]
        self.repository.create_snapshot(snapshot, entries, license_manifest, external_refs)
        return snapshot

    def _cleanup_staging(self, source_dir: Path) -> None:
        snapshots_dir = layout.snapshots_dir(source_dir)
        if not snapshots_dir.exists():
            return
        for path in snapshots_dir.glob(".staging-*"):
            shutil.rmtree(path, ignore_errors=True)

    # ------------------------------------------------------------ pointer
    def _activate_pointer(
        self,
        source_id: str,
        snapshot_id: str,
        *,
        activated_by: str,
        previous: str | None,
    ) -> None:
        snapshot = self.repository.get_snapshot(snapshot_id)
        if snapshot is None:
            raise SnapshotError(ErrorCode.SNAPSHOT_NOT_FOUND, f"unknown snapshot {snapshot_id}")
        self._require_verified_on_disk(snapshot)
        license_manifest = self.repository.license_for_source_commit(
            source_id, snapshot.commit_sha
        )
        if license_manifest is not None and license_manifest.requires_review:
            raise LicenseReviewRequiredError(
                f"cannot activate snapshot {snapshot_id}: license is unconfirmed",
                details={"snapshot_id": snapshot_id},
            )
        self.repository.set_active_pointer(
            source_id,
            snapshot_id,
            activated_by=activated_by,
            previous_snapshot_id=previous,
        )
        self._write_current_json(source_id, snapshot)

    def activate(self, snapshot_id: str, *, force: bool = False) -> SnapshotMetadata:
        snapshot = self.repository.get_snapshot(snapshot_id)
        if snapshot is None:
            raise SnapshotError(ErrorCode.SNAPSHOT_NOT_FOUND, f"unknown snapshot {snapshot_id}")
        self._require_verified_on_disk(snapshot)
        license_manifest = self.repository.license_for_source_commit(
            snapshot.source_id, snapshot.commit_sha
        )
        if license_manifest is not None and license_manifest.requires_review and not force:
            raise LicenseReviewRequiredError(
                f"cannot activate snapshot {snapshot_id}: license is unconfirmed "
                "(use force=True only after human review)",
                details={"snapshot_id": snapshot_id},
            )
        previous = self.repository.get_active(snapshot.source_id)
        self.repository.set_active_pointer(
            snapshot.source_id,
            snapshot_id,
            activated_by="manual",
            previous_snapshot_id=previous.snapshot_id if previous else None,
        )
        self._write_current_json(snapshot.source_id, snapshot)
        return snapshot

    def rollback(self, source_id: str) -> SnapshotMetadata:
        pointer = self.repository.rollback_pointer(source_id)
        if pointer is None:
            raise MirrorError(
                ErrorCode.MIRROR_ROLLBACK_FAILED,
                f"source {source_id} has no previous active snapshot to roll back to",
            )
        snapshot = self.repository.get_snapshot(pointer.snapshot_id)
        if snapshot is None:
            raise MirrorError(
                ErrorCode.MIRROR_ROLLBACK_FAILED,
                f"rollback target {pointer.snapshot_id} missing",
            )
        self._write_current_json(source_id, snapshot)
        return snapshot

    def get_active(self, source_id: str) -> SnapshotMetadata | None:
        pointer = self.repository.get_active(source_id)
        if pointer is None:
            return None
        snapshot = self.repository.get_snapshot(pointer.snapshot_id)
        if snapshot is None:
            return None
        self._reconcile_current_json(source_id, pointer, snapshot)
        return snapshot

    def _write_current_json(self, source_id: str, snapshot: SnapshotMetadata) -> None:
        source_dir = layout.source_root(self.sources_root, source_id)
        source_dir.mkdir(parents=True, exist_ok=True)
        pointer = self.repository.get_active(source_id)
        payload = json.dumps(
            {
                "source_id": source_id,
                "snapshot_id": snapshot.snapshot_id,
                "commit_sha": snapshot.commit_sha,
                "previous_snapshot_id": pointer.previous_snapshot_id if pointer else None,
                "activated_at": (
                    pointer.activated_at.isoformat() if pointer and pointer.activated_at else None
                ),
                "updated_at": datetime.now().astimezone().replace(tzinfo=None).isoformat(),
            },
            ensure_ascii=False,
            sort_keys=True,
            indent=2,
        )
        with AtomicFileWriter(layout.current_json_path(source_dir)) as writer:
            writer.write(payload)

    def _reconcile_current_json(
        self,
        source_id: str,
        pointer: ActivePointer,
        snapshot: SnapshotMetadata,
    ) -> None:
        current = layout.current_json_path(layout.source_root(self.sources_root, source_id))
        if not current.exists():
            self._write_current_json(source_id, snapshot)
            return
        try:
            data = json.loads(current.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            self._write_current_json(source_id, snapshot)
            return
        if data.get("snapshot_id") != pointer.snapshot_id:
            self._write_current_json(source_id, snapshot)

    # ------------------------------------------------------------ diff
    def _store_diff(
        self,
        source_id: str,
        previous: SnapshotMetadata,
        current: SnapshotMetadata,
        *,
        to_files: list[FileManifestEntry],
        to_license: LicenseManifest,
        to_external: list[ExternalReference],
    ) -> None:
        from_files = self.repository.snapshot_files(previous.snapshot_id)
        from_license = self.repository.license_for_source_commit(
            previous.source_id, previous.commit_sha
        )
        from_external = self.repository.external_references(previous.snapshot_id)
        summary, changes = build_source_diff(
            from_files,
            to_files,
            from_license_id=from_license.license_id if from_license else None,
            to_license_id=to_license.license_id,
            from_license_review=from_license.requires_review if from_license else True,
            to_license_review=to_license.requires_review,
            from_status_file=(
                (previous.status_file_path, previous.status_file_hash)
                if previous.status_file_path
                else None
            ),
            to_status_file=(
                (current.status_file_path, current.status_file_hash)
                if current.status_file_path
                else None
            ),
            from_external=from_external,
            to_external=to_external,
        )
        self.repository.create_diff(
            source_id,
            from_snapshot=previous,
            to_snapshot=current,
            summary=summary,
            changes=changes,
        )

    def diff(
        self,
        from_snapshot_id: str,
        to_snapshot_id: str,
    ) -> tuple[DiffSummary, list[DiffChange]]:
        """Compute a source diff between two snapshots (persists when created by sync)."""
        from_snapshot = self.repository.get_snapshot(from_snapshot_id)
        to_snapshot = self.repository.get_snapshot(to_snapshot_id)
        if from_snapshot is None or to_snapshot is None:
            raise DiffError(ErrorCode.DIFF_FAILED, "both snapshots must exist")
        from_files = self.repository.snapshot_files(from_snapshot_id)
        to_files = self.repository.snapshot_files(to_snapshot_id)
        from_license = self.repository.license_for_source_commit(
            from_snapshot.source_id, from_snapshot.commit_sha
        )
        to_license = self.repository.license_for_source_commit(
            to_snapshot.source_id, to_snapshot.commit_sha
        )
        from_external = self.repository.external_references(from_snapshot_id)
        to_external = self.repository.external_references(to_snapshot_id)
        summary, changes = build_source_diff(
            from_files,
            to_files,
            from_license_id=from_license.license_id if from_license else None,
            to_license_id=to_license.license_id if to_license else None,
            from_license_review=from_license.requires_review if from_license else True,
            to_license_review=to_license.requires_review if to_license else True,
            from_status_file=(
                (from_snapshot.status_file_path, from_snapshot.status_file_hash)
                if from_snapshot.status_file_path
                else None
            ),
            to_status_file=(
                (to_snapshot.status_file_path, to_snapshot.status_file_hash)
                if to_snapshot.status_file_path
                else None
            ),
            from_external=from_external,
            to_external=to_external,
        )
        return summary, changes

    # ------------------------------------------------------------ misc
    def list_snapshots(self, source_id: str) -> list[SnapshotMetadata]:
        return self.repository.list_snapshots(source_id)

    def register_external(self, source_id: str, ref: ExternalReference) -> None:
        active = self.get_active(source_id)
        if active is None:
            raise MirrorError(
                ErrorCode.EXTERNAL_REF_INVALID,
                f"cannot register external reference: source {source_id} has no active snapshot",
            )
        self.repository.register_external_reference(source_id, active.snapshot_id, ref)
