"""Compute a source-level diff between two snapshots.

S2 produces source-layer changes (files, paths, hashes, license, status file,
external references) only; knowledge/rule/skill impact is computed in later
stages from this model.
"""

from __future__ import annotations

from collections import defaultdict

from aes_book.model import (
    ChangeKind,
    DiffChange,
    DiffSummary,
    ExternalReference,
    FileManifestEntry,
)


def files_by_path(files: list[FileManifestEntry]) -> dict[str, FileManifestEntry]:
    return {entry.rel_path.replace("\\", "/"): entry for entry in files}


def _rename_pairs(
    removed: list[FileManifestEntry],
    added: list[FileManifestEntry],
) -> tuple[list[tuple[FileManifestEntry, FileManifestEntry]], list[FileManifestEntry], list[FileManifestEntry]]:
    """Match added files to removed files with identical content (rename)."""
    by_sha: dict[str, list[FileManifestEntry]] = defaultdict(list)
    for entry in removed:
        by_sha[entry.sha256].append(entry)
    pairs: list[tuple[FileManifestEntry, FileManifestEntry]] = []
    remaining_added: list[FileManifestEntry] = []
    for entry in sorted(added, key=lambda e: e.rel_path):
        candidates = by_sha.get(entry.sha256, [])
        if candidates:
            pairs.append((candidates.pop(0), entry))
            if not candidates:
                del by_sha[entry.sha256]
        else:
            remaining_added.append(entry)
    remaining_removed = [e for values in by_sha.values() for e in values]
    return pairs, remaining_removed, remaining_added


def build_source_diff(
    from_files: list[FileManifestEntry],
    to_files: list[FileManifestEntry],
    *,
    from_license_id: str | None,
    to_license_id: str | None,
    from_license_review: bool,
    to_license_review: bool,
    from_status_file: tuple[str, str] | None,
    to_status_file: tuple[str, str] | None,
    from_external: list[ExternalReference],
    to_external: list[ExternalReference],
) -> tuple[DiffSummary, list[DiffChange]]:
    """Build (summary, changes). `from_*` empty means the first snapshot."""
    old = files_by_path(from_files)
    new = files_by_path(to_files)
    common_paths = sorted(set(old) & set(new))
    only_old_paths = sorted(set(old) - set(new))
    only_new_paths = sorted(set(new) - set(old))

    changes: list[DiffChange] = []
    modified: list[DiffChange] = []
    for path in common_paths:
        if old[path].sha256 != new[path].sha256:
            modified.append(
                DiffChange(
                    change_kind=ChangeKind.MODIFIED,
                    rel_path=path,
                    from_sha=old[path].sha256,
                    to_sha=new[path].sha256,
                )
            )

    removed = [old[path] for path in only_old_paths]
    added = [new[path] for path in only_new_paths]
    renamed_pairs, remaining_removed, remaining_added = _rename_pairs(removed, added)

    for from_entry, to_entry in renamed_pairs:
        changes.append(
            DiffChange(
                change_kind=ChangeKind.RENAMED,
                rel_path=to_entry.rel_path,
                from_rel_path=from_entry.rel_path,
                from_sha=from_entry.sha256,
                to_sha=to_entry.sha256,
            )
        )
    for entry in remaining_added:
        changes.append(
            DiffChange(
                change_kind=ChangeKind.ADDED,
                rel_path=entry.rel_path,
                to_sha=entry.sha256,
            )
        )
    for entry in remaining_removed:
        changes.append(
            DiffChange(
                change_kind=ChangeKind.DELETED,
                rel_path=entry.rel_path,
                from_sha=entry.sha256,
            )
        )
    changes.extend(modified)
    changes.sort(key=lambda change: change.rel_path)

    from_urls = {ref.repository_url for ref in from_external}
    to_urls = {ref.repository_url for ref in to_external}
    summary = DiffSummary(
        added=sum(1 for c in changes if c.change_kind is ChangeKind.ADDED),
        modified=sum(1 for c in changes if c.change_kind is ChangeKind.MODIFIED),
        deleted=sum(1 for c in changes if c.change_kind is ChangeKind.DELETED),
        renamed=sum(1 for c in changes if c.change_kind is ChangeKind.RENAMED),
        license_changed=(
            from_license_id != to_license_id
            or from_license_review != to_license_review
        ),
        status_file_changed=(from_status_file != to_status_file),
        external_references_changed=(from_urls != to_urls),
    )
    return summary, changes
