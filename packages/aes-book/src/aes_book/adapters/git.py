"""Git source adapter: clone/fetch mirror, pin commit, export immutable tree."""

from __future__ import annotations

import shutil
import tarfile
from pathlib import Path

from aes_book.adapters.base import FetchedTree, SourceAdapter
from aes_book.errors import GitError, SourceUnsupportedError, SyncError
from aes_book.model import SourceDefinition, SourceKind, SourceStatus, SourceStatusInfo
from aes_book.util.git import GitRunner, is_commit_sha, validate_git_url
from aes_core.errors import ErrorCode


class GitSourceAdapter(SourceAdapter):
    """Git-backed source (remote URL, file URL or local fixture path)."""

    supported_kinds = frozenset({SourceKind.GIT, SourceKind.LOCAL_GIT})

    def __init__(self, runner: GitRunner | None = None) -> None:
        self.runner = runner or GitRunner()

    def validate_definition(self, definition: SourceDefinition) -> None:
        if definition.kind not in self.supported_kinds:
            raise SourceUnsupportedError(
                ErrorCode.SOURCE_UNSUPPORTED,
                f"source kind {definition.kind.value!r} is not supported by the git adapter",
            )
        validate_git_url(definition.repository_url)
        if not definition.default_branch.strip():
            raise GitError(ErrorCode.SOURCE_INVALID, "default_branch must not be empty")
        if definition.pinned_commit is not None and not is_commit_sha(definition.pinned_commit):
            raise GitError(
                ErrorCode.SOURCE_INVALID,
                f"pinned_commit must be a full 40-hex SHA, got {definition.pinned_commit!r}",
            )

    def probe(self, definition: SourceDefinition) -> bool:
        try:
            self.validate_definition(definition)
        except Exception:
            return False
        return self.runner.ls_remote(definition.repository_url)

    def _resolve_target(
        self,
        definition: SourceDefinition,
        mirror: Path,
    ) -> tuple[str, str]:
        """Return (commit_sha, branch) for the pinned revision."""
        if definition.pinned_commit:
            sha = self.runner.resolve_commit(mirror, definition.pinned_commit)
            if sha is None:
                raise SyncError(
                    ErrorCode.SNAPSHOT_NOT_FOUND,
                    f"pinned commit {definition.pinned_commit} not found in mirror",
                )
            branch = definition.pinned_branch or definition.default_branch
            return sha, branch

        branch = definition.pinned_branch or definition.default_branch
        for ref in (
            f"refs/remotes/origin/{branch}",
            f"refs/heads/{branch}",
            branch,
        ):
            sha = self.runner.resolve_commit(mirror, ref)
            if sha is not None:
                return sha, branch
        remote_default = self.runner.default_remote_branch(mirror, branch)
        if remote_default != branch:
            for ref in (
                f"refs/remotes/origin/{remote_default}",
                f"refs/heads/{remote_default}",
                remote_default,
            ):
                sha = self.runner.resolve_commit(mirror, ref)
                if sha is not None:
                    return sha, remote_default
        raise SyncError(
            ErrorCode.SNAPSHOT_NOT_FOUND,
            f"branch {branch!r} not found in mirror (tried refs/remotes/origin, refs/heads)",
        )

    def fetch(self, definition: SourceDefinition, mirror_root: Path, dest_dir: Path) -> FetchedTree:
        self.validate_definition(definition)
        mirror_root.mkdir(parents=True, exist_ok=True)
        mirror = mirror_root / f"{definition.source_id}.git"
        if mirror.exists():
            self.runner.fetch(mirror)
        else:
            self.runner.clone_bare(definition.repository_url, mirror)

        sha, branch = self._resolve_target(definition, mirror)
        tar_path = mirror_root / f".archive-{sha}.tar"
        try:
            free_bytes = shutil.disk_usage(mirror_root).free
            if free_bytes < 16 * 1024 * 1024:
                raise SyncError(
                    ErrorCode.SYNC_FAILED,
                    f"insufficient free disk space for snapshot export: {free_bytes} bytes free",
                )
            self.runner.archive(mirror, sha, tar_path)
            dest_dir.mkdir(parents=True, exist_ok=True)
            _extract_tar_safely(tar_path, dest_dir)
        finally:
            tar_path.unlink(missing_ok=True)
        return FetchedTree(
            source_dir=dest_dir,
            commit_sha=sha,
            branch=branch,
            repository_url=definition.repository_url,
        )

    def status(self, definition: SourceDefinition, mirror_root: Path) -> SourceStatusInfo:
        self.validate_definition(definition)
        mirror = mirror_root / f"{definition.source_id}.git"
        if not mirror.exists():
            return SourceStatusInfo(SourceStatus.CONFIGURED, message="mirror not cloned yet")
        head = self.runner.mirror_head(mirror)
        try:
            remote = self.runner.resolve_commit(
                mirror,
                f"refs/remotes/origin/{definition.pinned_branch or definition.default_branch}",
            )
        except GitError:
            remote = None
        return SourceStatusInfo(
            status=SourceStatus.READY if head else SourceStatus.CONFIGURED,
            remote_commit=remote,
            mirror_commit=head,
            message="mirror present" if head else "mirror present but no local HEAD",
        )


def _extract_tar_safely(tar_path: Path, dest_dir: Path) -> None:
    """Extract a git archive tar with strict member validation."""
    try:
        with tarfile.open(tar_path, "r:") as tar:
            tar.extractall(dest_dir, filter="data")
    except (tarfile.TarError, OSError) as exc:
        raise SyncError(
            ErrorCode.SYNC_FAILED,
            f"unsafe or unreadable archive member while extracting snapshot: {exc}",
            details={"archive": str(tar_path)},
            cause=exc,
        ) from exc
