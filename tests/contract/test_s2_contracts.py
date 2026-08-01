"""S2 public contract tests: enums, snapshot schema conformance, invariants."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

import yaml
from jsonschema import Draft202012Validator

from aes_book.adapters import GitSourceAdapter
from aes_book.errors import LicenseReviewRequiredError
from aes_book.license.detector import detect_source_license, ensure_packaging_allowed
from aes_book.mirror import layout
from aes_book.model import (
    ChangeKind,
    ExternalReferenceStatus,
    FileManifestEntry,
    FileType,
    LicenseDetectionMethod,
    LicenseReviewStatus,
    SnapshotMetadata,
    SnapshotStatus,
    SourceKind,
    SourceStatus,
    SyncRunStatus,
)
from aes_book.policy import default_ai_agent_book_definition
from aes_book.storage import models as storage_models
from aes_book.util.git import is_commit_sha, validate_git_url
from aes_core.errors import ErrorCode, ReviewRequiredError


def test_source_status_contract_values() -> None:
    assert SourceStatus.REVIEW_REQUIRED.value == "REVIEW_REQUIRED"
    assert SourceStatus.SUPERSEDED.value == "SUPERSEDED"
    assert SourceStatus.ARCHIVED.value == "ARCHIVED"


def test_snapshot_status_contract_values() -> None:
    assert SnapshotStatus.READY.value == "READY"
    assert SnapshotStatus.SUPERSEDED.value == "SUPERSEDED"


def test_change_kind_contract_values() -> None:
    assert ChangeKind.RENAMED.value == "RENAMED"
    assert ChangeKind.DELETED.value == "DELETED"


def test_sync_run_status_contract_values() -> None:
    assert SyncRunStatus.FAILED.value == "FAILED"


def test_license_review_contract_values() -> None:
    assert LicenseReviewStatus.PENDING.value == "PENDING"
    assert LicenseDetectionMethod.NONE_FOUND.value == "none_found"
    assert ExternalReferenceStatus.REGISTERED.value == "REGISTERED"


def test_snapshot_metadata_conforms_to_frozen_schema(repo_root: Path) -> None:
    schema = yaml.safe_load(
        (repo_root / "schemas" / "source-snapshot.schema.yaml").read_text(encoding="utf-8")
    )
    validator = Draft202012Validator(schema)
    now = datetime.fromisoformat("2026-08-02T00:00:00")
    snapshot = SnapshotMetadata(
        snapshot_id="ai-agent-book:abc",
        source_id="ai-agent-book",
        repository_url="https://github.com/bojieli/ai-agent-book",
        branch="main",
        commit_sha="0123456789abcdef0123456789abcdef01234567",
        sync_time=now,
        canonical_language="zh-CN",
        canonical_path="book/",
        license_id="Apache-2.0",
        license_review_required=False,
        file_count=100,
        chapter_count=10,
        experiment_count=95,
        external_repository_count=22,
        content_hash="0" * 64,
        manifest_hash="1" * 64,
        status=SnapshotStatus.READY,
        status_file_path="docs/EXPERIMENT_STATUS.md",
        status_file_hash="2" * 64,
        parser_version="0.1.0",
        meta={},
        created_at=now,
    )
    errors = list(validator.iter_errors(snapshot.to_dict()))
    assert not errors, errors


def test_review_required_uses_review_required_error() -> None:
    entry = FileManifestEntry(
        rel_path="book/chapter1.md",
        size=4,
        sha256="0" * 64,
        file_type=FileType.MARKDOWN,
        is_canonical=True,
        is_translation=False,
    )
    manifest = detect_source_license([entry], Path("."))
    assert manifest.requires_review is True
    try:
        ensure_packaging_allowed(manifest, context="test")
    except LicenseReviewRequiredError as exc:
        assert exc.is_review_required is True
        assert exc.code is ErrorCode.REVIEW_REQUIRED
        assert isinstance(exc, ReviewRequiredError)
    else:
        raise AssertionError("packaging must be blocked for unconfirmed licenses")


def test_git_adapter_implements_source_adapter_contract() -> None:
    adapter = GitSourceAdapter()
    assert SourceKind.GIT in adapter.supported_kinds
    assert SourceKind.LOCAL_GIT in adapter.supported_kinds
    for method in ("probe", "validate_definition", "fetch", "status"):
        assert callable(getattr(adapter, method))


def test_ai_agent_book_is_a_plain_git_source_definition() -> None:
    definition = default_ai_agent_book_definition()
    assert definition.kind is SourceKind.GIT
    validate_git_url(definition.repository_url)


def test_all_s2_tables_registered_in_orm_metadata() -> None:
    names = set(storage_models.Base.metadata.tables)
    for table in (
        "source_definitions",
        "source_snapshots",
        "source_files",
        "source_sync_runs",
        "source_diffs",
        "source_diff_changes",
        "license_manifests",
        "external_references",
        "active_snapshot_pointer",
    ):
        assert table in names


def test_mirror_layout_is_root_confined(tmp_path: Path) -> None:
    root = tmp_path / "sources"
    source_dir = layout.source_root(root, "ai-agent-book")
    assert source_dir.is_relative_to(root)
    assert layout.snapshot_dir(source_dir, "a" * 40).is_relative_to(root)
    assert layout.current_json_path(source_dir).is_relative_to(root)


def test_commit_sha_contract() -> None:
    assert is_commit_sha("0123456789abcdef0123456789abcdef01234567")


def test_error_codes_for_s2_are_stable() -> None:
    assert ErrorCode.SNAPSHOT_EXISTS.value == "snapshot.exists"
    assert ErrorCode.SNAPSHOT_INTEGRITY.value == "snapshot.integrity"
    assert ErrorCode.SYNC_FAILED.value == "sync.failed"
    assert ErrorCode.GIT_TIMEOUT.value == "git.timeout"
    assert ErrorCode.LICENSE_UNKNOWN.value == "license.unknown"
