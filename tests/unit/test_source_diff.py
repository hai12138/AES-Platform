"""Source diff builder: add/modify/delete/rename and flag changes."""

from __future__ import annotations

from aes_book.diff.builder import build_source_diff
from aes_book.model import (
    ChangeKind,
    ExternalReference,
    ExternalReferenceStatus,
    ExternalReferenceType,
    FileManifestEntry,
    FileType,
)


def _entry(rel: str, sha: str) -> FileManifestEntry:
    return FileManifestEntry(
        rel_path=rel,
        size=len(sha),
        sha256=sha,
        file_type=FileType.MARKDOWN,
        is_canonical=True,
        is_translation=False,
    )


def _ref(url: str) -> ExternalReference:
    return ExternalReference(
        repository_url=url,
        referenced_by="README.md",
        commit_sha=None,
        branch=None,
        license_id=None,
        reference_type=ExternalReferenceType.UNKNOWN,
        status=ExternalReferenceStatus.REGISTERED,
        license_review_required=True,
    )


def test_diff_detects_add_modify_delete() -> None:
    old = [
        _entry("book/a.md", "1" * 64),
        _entry("book/b.md", "2" * 64),
    ]
    new = [
        _entry("book/a.md", "3" * 64),
        _entry("book/c.md", "4" * 64),
    ]
    summary, changes = build_source_diff(
        old,
        new,
        from_license_id="Apache-2.0",
        to_license_id="Apache-2.0",
        from_license_review=False,
        to_license_review=False,
        from_status_file=None,
        to_status_file=None,
        from_external=[],
        to_external=[],
    )
    kinds = {change.change_kind for change in changes}
    assert kinds == {ChangeKind.MODIFIED, ChangeKind.ADDED, ChangeKind.DELETED}
    assert summary.added == 1
    assert summary.modified == 1
    assert summary.deleted == 1
    assert summary.renamed == 0


def test_diff_detects_rename_by_content() -> None:
    old = [_entry("book/old.md", "7" * 64)]
    new = [_entry("book/new.md", "7" * 64)]
    summary, changes = build_source_diff(
        old,
        new,
        from_license_id=None,
        to_license_id=None,
        from_license_review=True,
        to_license_review=True,
        from_status_file=None,
        to_status_file=None,
        from_external=[],
        to_external=[],
    )
    assert summary.renamed == 1
    assert changes[0].change_kind is ChangeKind.RENAMED
    assert changes[0].from_rel_path == "book/old.md"
    assert changes[0].rel_path == "book/new.md"


def test_diff_flags_license_status_and_external_changes() -> None:
    old = [_entry("book/a.md", "1" * 64)]
    new = [_entry("book/a.md", "1" * 64)]
    summary, _ = build_source_diff(
        old,
        new,
        from_license_id="Apache-2.0",
        to_license_id="MIT",
        from_license_review=False,
        to_license_review=False,
        from_status_file=("docs/EXPERIMENT_STATUS.md", "a" * 64),
        to_status_file=("docs/EXPERIMENT_STATUS.md", "b" * 64),
        from_external=[_ref("https://a.example/x.git")],
        to_external=[_ref("https://b.example/y.git")],
    )
    assert summary.license_changed is True
    assert summary.status_file_changed is True
    assert summary.external_references_changed is True
    assert summary.added == 0
    assert summary.modified == 0


def test_first_snapshot_diff_marks_everything_added() -> None:
    new = [_entry("book/a.md", "1" * 64)]
    summary, changes = build_source_diff(
        [],
        new,
        from_license_id=None,
        to_license_id="Apache-2.0",
        from_license_review=True,
        to_license_review=False,
        from_status_file=None,
        to_status_file=None,
        from_external=[],
        to_external=[],
    )
    assert summary.added == 1
    assert changes[0].change_kind is ChangeKind.ADDED
    assert summary.license_changed is True
