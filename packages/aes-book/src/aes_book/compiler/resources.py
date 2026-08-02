"""Link/image resource resolution with path safety (never downloads)."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

from aes_book.compiler.blocks import FileCompileResult
from aes_book.compiler.model import (
    BlockType,
    CompileDiagnostic,
    DiagnosticLevel,
    SourceBlock,
    SourceResource,
)
from aes_core.errors import PathSafetyError
from aes_core.paths import resolve_within_root

REMOTE_SCHEMES = ("http://", "https://", "//", "data:", "ftp://")
def _is_remote(target: str) -> bool:
    return target.startswith(REMOTE_SCHEMES)


def _github_repo_parts(target: str) -> tuple[str, str, str] | None:
    """Return (owner, repo, ref_type) for github.com URLs, else None."""
    if not target.startswith(("https://github.com/", "http://github.com/", "github.com/")):
        return None
    stripped = target.split("github.com/", 1)[1].rstrip("/")
    parts = stripped.split("/")
    if len(parts) < 2:
        return None
    owner, repo = parts[0], parts[1]
    ref_type = ""
    if len(parts) >= 4 and parts[2] in ("tree", "blob"):
        ref_type = "branch/tag"
    elif len(parts) >= 4 and parts[2] == "commit":
        ref_type = "commit"
    elif len(parts) >= 4 and parts[2] == "releases":
        ref_type = "tag"
    return owner, repo, ref_type


def resolve_resources(
    file_result: FileCompileResult,
    snapshot_files_dir: Path,
    manifest: dict[str, str],
    external_repo_urls: set[str],
) -> tuple[list[SourceResource], list[CompileDiagnostic]]:
    """Resolve every resource and upgrade external-repo LINK blocks."""
    resolved: list[SourceResource] = []
    diagnostics: list[CompileDiagnostic] = []
    for resource in file_result.resources:
        target = resource.resource_path
        if _is_remote(target):
            github = _github_repo_parts(target)
            kind = "EXTERNAL_REPOSITORY" if github else resource.kind
            entry = replace(
                resource,
                kind=kind,
                target_type="REMOTE",
                is_remote=True,
                exists=False,
                inside_snapshot=False,
                meta={
                    **resource.meta,
                    "github": github,
                    "external_reference_match": target.rstrip("/") in external_repo_urls,
                },
            )
            resolved.append(entry)
            if github:
                _upgrade_link_block(file_result, resource.referenced_by_block_id, target, github)
            continue
        if target.startswith("#"):
            resolved.append(
                replace(resource, target_type="ANCHOR", is_remote=False, exists=False, inside_snapshot=True)
            )
            continue
        if not target:
            resolved.append(replace(resource, target_type="EMPTY"))
            continue
        try:
            resolved_path = resolve_within_root(snapshot_files_dir, target, must_exist=False)
        except PathSafetyError as exc:
            resolved.append(
                replace(
                    resource,
                    target_type="ESCAPE",
                    is_remote=False,
                    exists=False,
                    inside_snapshot=False,
                )
            )
            diagnostics.append(
                CompileDiagnostic(
                    document_id=None,
                    block_id=resource.referenced_by_block_id,
                    level=DiagnosticLevel.ERROR,
                    code="resource-escape",
                    message=f"resource path escapes snapshot root: {target!r}",
                    line_no=None,
                    meta={"target": target},
                )
            )
            continue
        root = snapshot_files_dir.resolve()
        rel = resolved_path.relative_to(root).as_posix()
        exists = rel in manifest
        resolved.append(
            replace(
                resource,
                resource_path=rel,
                target_type="LOCAL" if exists else "MISSING",
                exists=exists,
                inside_snapshot=True,
                is_remote=False,
            )
        )
        if not exists:
            diagnostics.append(
                CompileDiagnostic(
                    document_id=None,
                    block_id=resource.referenced_by_block_id,
                    level=DiagnosticLevel.WARNING,
                    code="missing-resource",
                    message=f"referenced resource missing in snapshot: {target!r}",
                    line_no=None,
                    meta={"target": target},
                )
            )
    return resolved, diagnostics


def _upgrade_link_block(
    file_result: FileCompileResult,
    block_id: str,
    target: str,
    github: tuple[str, str, str],
) -> None:
    for index, block in enumerate(file_result.blocks):
        if block.snapshot_block_id != block_id or block.block_type is not BlockType.LINK:
            continue
        upgraded = replace(
            block,
            block_type=BlockType.EXTERNAL_REPOSITORY_REFERENCE,
            meta={
                **block.meta,
                "href": target,
                "owner": github[0],
                "repo": github[1],
                "ref_type": github[2],
            },
        )
        file_result.blocks[index] = upgraded
        return
