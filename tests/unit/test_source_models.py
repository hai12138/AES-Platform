"""Domain model roundtrips and enum stability."""

from __future__ import annotations

from datetime import datetime

from aes_book.model import (
    ChangeKind,
    DiffChange,
    DiffSummary,
    ExternalReference,
    ExternalReferenceStatus,
    ExternalReferenceType,
    FileManifestEntry,
    FileType,
    LicenseDetectionMethod,
    LicenseManifest,
    LicenseReviewStatus,
    SnapshotMetadata,
    SnapshotStatus,
    SourceDefinition,
    SourceKind,
    SourceStatus,
    SyncRunStatus,
)


def test_source_kind_values_stable() -> None:
    assert [kind.value for kind in SourceKind] == [
        "git", "local_git", "local_dir", "web", "document",
    ]


def test_source_status_values_stable() -> None:
    assert [status.value for status in SourceStatus] == [
        "DISCOVERED", "CONFIGURED", "SYNCING", "READY", "FAILED",
        "REVIEW_REQUIRED", "SUPERSEDED", "ARCHIVED",
    ]


def test_snapshot_status_values_stable() -> None:
    assert [status.value for status in SnapshotStatus] == ["READY", "SUPERSEDED", "ARCHIVED"]


def test_change_kind_values_stable() -> None:
    assert [kind.value for kind in ChangeKind] == ["ADDED", "MODIFIED", "DELETED", "RENAMED"]


def test_source_definition_roundtrip() -> None:
    definition = SourceDefinition(
        source_id="ai-agent-book",
        kind=SourceKind.GIT,
        name="book",
        repository_url="https://example.com/repo.git",
        default_branch="main",
        canonical_language="zh-CN",
        canonical_path="book/",
        config={"declared_license": "Apache-2.0"},
    )
    restored = SourceDefinition.from_dict(definition.to_dict())
    assert restored == definition


def test_snapshot_metadata_roundtrip() -> None:
    now = datetime.fromisoformat("2026-08-02T00:00:00")
    snapshot = SnapshotMetadata(
        snapshot_id="ai-agent-book:abc",
        source_id="ai-agent-book",
        repository_url="https://example.com/repo.git",
        branch="main",
        commit_sha="a" * 40,
        sync_time=now,
        canonical_language="zh-CN",
        canonical_path="book/",
        license_id="Apache-2.0",
        license_review_required=False,
        file_count=10,
        chapter_count=10,
        experiment_count=95,
        external_repository_count=22,
        content_hash="b" * 64,
        manifest_hash="c" * 64,
        status=SnapshotStatus.READY,
        status_file_path="docs/EXPERIMENT_STATUS.md",
        status_file_hash="d" * 64,
        parser_version="0.1.0",
        meta={"experiment_roots": ["chapter1"]},
        created_at=now,
    )
    restored = SnapshotMetadata.from_dict(snapshot.to_dict())
    assert restored == snapshot
    assert restored.to_dict()["license"] == "Apache-2.0"


def test_license_manifest_roundtrip() -> None:
    manifest = LicenseManifest(
        license_id=None,
        license_file_path=None,
        detection_method=LicenseDetectionMethod.NONE_FOUND,
        confidence=0.0,
        allow_local_clone=False,
        allow_redistribution=False,
        allow_packaging=False,
        requires_review=True,
        review_status=LicenseReviewStatus.PENDING,
    )
    restored = LicenseManifest.from_dict(manifest.to_dict())
    assert restored == manifest


def test_diff_change_roundtrip() -> None:
    change = DiffChange(
        change_kind=ChangeKind.RENAMED,
        rel_path="b.md",
        from_rel_path="a.md",
        from_sha="1" * 64,
        to_sha="1" * 64,
    )
    restored = DiffChange.from_dict(change.to_dict())
    assert restored == change


def test_diff_summary_roundtrip() -> None:
    summary = DiffSummary(
        added=1, modified=2, deleted=3, renamed=4,
        license_changed=True,
        status_file_changed=False,
        external_references_changed=True,
    )
    assert DiffSummary.from_dict(summary.to_dict()) == summary


def test_external_reference_roundtrip() -> None:
    ref = ExternalReference(
        repository_url="https://github.com/example/ext.git",
        referenced_by="README.md",
        commit_sha="0123456789abcdef0123456789abcdef01234567",
        branch=None,
        license_id=None,
        reference_type=ExternalReferenceType.UNKNOWN,
        status=ExternalReferenceStatus.REGISTERED,
        license_review_required=True,
    )
    restored = ExternalReference.from_dict(ref.to_dict())
    assert restored == ref


def test_sync_run_status_stable() -> None:
    assert [status.value for status in SyncRunStatus] == ["RUNNING", "SUCCEEDED", "FAILED"]
