"""Safe git process runner and URL validation.

Security guarantees:
* subprocess with an argument list only (no shell);
* `--` separators before URLs/paths;
* GIT_TERMINAL_PROMPT=0 and a missing askpass program -> credential prompts fail;
* GIT_CONFIG_NOSYSTEM=1 and core.hooksPath=<empty dir> -> no hooks, no system config;
* submodule.recurse=false and --no-recurse-submodules -> submodules never initialized;
* every command has a timeout.
"""

from __future__ import annotations

import os
import re
import subprocess
import tempfile
from pathlib import Path

from aes_book.errors import GitError, SourceUrlError
from aes_core.errors import ErrorCode

COMMIT_SHA_RE = re.compile(r"^[0-9a-f]{40}$")
_SCP_LIKE_RE = re.compile(r"^[A-Za-z0-9_.-]+@[A-Za-z0-9_.-]+:.+$")
_ALLOWED_URL_CHARS = re.compile(r"^[A-Za-z0-9@:._~\-/%?#&=+,!\[\]]+$")
_ALLOWED_SCHEMES = ("https://", "http://", "file://")


def is_commit_sha(value: str) -> bool:
    return bool(COMMIT_SHA_RE.match(value))


def validate_git_url(url: str) -> str:
    """Validate a git URL or local path; raise SourceUrlError when unsafe."""
    if not isinstance(url, str) or not url.strip():
        raise SourceUrlError(ErrorCode.SOURCE_URL_INVALID, "empty git URL")
    value = url.strip()
    if any(ord(ch) < 0x20 for ch in value):
        raise SourceUrlError(ErrorCode.SOURCE_URL_INVALID, "git URL contains control characters")
    if "\n" in value or " " in value:
        raise SourceUrlError(ErrorCode.SOURCE_URL_INVALID, "git URL must not contain whitespace")

    # Local absolute path (Windows drive / UNC / POSIX root) is normalized to
    # forward slashes so the char allowlist below stays URL-focused.
    expanded = os.path.expanduser(value)
    if Path(expanded).is_absolute():
        return Path(expanded).as_posix()

    if not _ALLOWED_URL_CHARS.match(value):
        raise SourceUrlError(
            ErrorCode.SOURCE_URL_INVALID,
            "git URL contains disallowed characters",
            details={"url": value[:80]},
        )

    if _SCP_LIKE_RE.match(value):
        return value
    lowered = value.lower()
    if any(lowered.startswith(scheme) for scheme in _ALLOWED_SCHEMES):
        return value
    raise SourceUrlError(
        ErrorCode.SOURCE_URL_INVALID,
        f"unsupported git URL scheme or path: {value[:80]!r} "
        "(allowed: https, http, file, scp-like, absolute local path)",
    )


class GitRunner:
    """Run git commands with isolation, hooks disabled and a timeout."""

    def __init__(self, timeout: float = 120.0) -> None:
        if timeout <= 0:
            raise ValueError("git timeout must be positive")
        self.timeout = timeout
        self._hooks_dir = Path(tempfile.mkdtemp(prefix="aes-git-hooks-"))

    @property
    def hooks_path(self) -> str:
        return str(self._hooks_dir)

    def _env(self) -> dict[str, str]:
        env = dict(os.environ)
        env["GIT_TERMINAL_PROMPT"] = "0"
        env["GIT_CONFIG_NOSYSTEM"] = "1"
        env["GIT_ASKPASS"] = str(self._hooks_dir / "no-askpass")
        env["LC_ALL"] = "C"
        return env

    def run(
        self,
        args: list[str],
        *,
        workdir: str | Path | None = None,
        timeout: float | None = None,
    ) -> subprocess.CompletedProcess:
        command = ["git", "-c", f"core.hooksPath={self.hooks_path}", "-c", "submodule.recurse=false"]
        command.extend(args)
        try:
            return subprocess.run(
                command,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=timeout or self.timeout,
                cwd=str(workdir) if workdir else None,
                env=self._env(),
                check=False,
            )
        except subprocess.TimeoutExpired as exc:
            raise GitError(
                ErrorCode.GIT_TIMEOUT,
                f"git command timed out after {timeout or self.timeout}s: {args[0] if args else '?'}",
                details={"args": args[:3]},
                cause=exc,
            ) from exc
        except OSError as exc:
            raise GitError(
                ErrorCode.GIT_OPERATION_FAILED,
                f"failed to execute git: {exc}",
                cause=exc,
            ) from exc

    def run_checked(self, args: list[str], *, workdir: str | Path | None = None) -> subprocess.CompletedProcess:
        proc = self.run(args, workdir=workdir)
        if proc.returncode != 0:
            raise GitError(
                ErrorCode.GIT_OPERATION_FAILED,
                f"git {' '.join(args)} failed (exit {proc.returncode})",
                details={"stderr": (proc.stderr or "")[-2000:]},
            )
        return proc

    def clone_bare(self, url: str, mirror_dir: str | Path) -> None:
        validate_git_url(url)
        self.run_checked(
            [
                "clone",
                "--bare",
                "--no-local",
                "--no-recurse-submodules",
                "--",
                url,
                str(mirror_dir),
            ]
        )
        # `git clone --no-local` from a local path may omit the fetch refspec;
        # without it subsequent fetches would not update remote-tracking refs.
        proc = self.run(["config", "--get", "remote.origin.fetch"], workdir=mirror_dir)
        if proc.returncode != 0 or not proc.stdout.strip():
            self.run_checked(
                ["config", "remote.origin.fetch", "+refs/heads/*:refs/remotes/origin/*"],
                workdir=mirror_dir,
            )

    def fetch(self, mirror_dir: str | Path) -> None:
        self.run_checked(
            [
                "fetch",
                "--no-recurse-submodules",
                "--prune",
                "origin",
                "+refs/heads/*:refs/remotes/origin/*",
            ],
            workdir=mirror_dir,
        )

    def ls_remote(self, url: str, timeout: float = 15.0) -> bool:
        try:
            validate_git_url(url)
            proc = self.run(["ls-remote", "--", url], timeout=timeout)
            return proc.returncode == 0
        except (SourceUrlError, GitError):
            return False

    def resolve_commit(self, mirror_dir: str | Path, rev: str) -> str | None:
        proc = self.run(
            ["rev-parse", "--verify", "--quiet", f"{rev}^{{commit}}"],
            workdir=mirror_dir,
        )
        if proc.returncode != 0:
            return None
        sha = proc.stdout.strip()
        return sha if is_commit_sha(sha) else None

    def default_remote_branch(self, mirror_dir: str | Path, fallback: str) -> str:
        proc = self.run(
            ["symbolic-ref", "--quiet", "refs/remotes/origin/HEAD"],
            workdir=mirror_dir,
        )
        if proc.returncode == 0:
            ref = proc.stdout.strip()
            if ref.startswith("refs/remotes/origin/"):
                return ref.removeprefix("refs/remotes/origin/")
        return fallback

    def archive(self, mirror_dir: str | Path, sha: str, output_path: str | Path) -> None:
        self.run_checked(
            ["archive", "--format=tar", f"--output={output_path}", "--", sha],
            workdir=mirror_dir,
        )

    def mirror_head(self, mirror_dir: str | Path) -> str | None:
        return self.resolve_commit(mirror_dir, "HEAD")
