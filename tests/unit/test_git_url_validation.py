"""Git URL/path validation and safe runner contracts."""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from aes_book.errors import SourceUrlError
from aes_book.util.git import GitRunner, is_commit_sha, validate_git_url
from aes_core.errors import ErrorCode, GitError


@pytest.mark.parametrize(
    "url",
    [
        "https://github.com/bojieli/ai-agent-book.git",
        "http://example.com/repo.git",
        "file:///srv/git/repo.git",
        "git@github.com:bojieli/ai-agent-book.git",
        "user@git.example.com:team/repo.git",
    ],
)
def test_valid_urls_accepted(url: str) -> None:
    assert validate_git_url(url)


def test_local_absolute_paths_normalized() -> None:
    raw = str(Path("C:/repo/fixture").resolve())
    value = validate_git_url(raw)
    assert "\\" not in value


@pytest.mark.parametrize(
    "url",
    [
        "",
        " ",
        "javascript:alert(1)",
        "ssh://git@host/repo.git",
        "git://host/repo.git",
        "https://host/repo;rm -rf /",
        "https://host/repo`echo pwned`",
        "https://host/repo$(id)",
        "https://host/repo|cmd",
        "https://host/repo\nexec",
        "https://host/repo with space",
        "https://host/repo<tag>",
    ],
)
def test_unsafe_urls_rejected(url: str) -> None:
    with pytest.raises(SourceUrlError):
        validate_git_url(url)


def test_commit_sha_validation() -> None:
    assert is_commit_sha("0123456789abcdef0123456789abcdef01234567")
    assert not is_commit_sha("short")
    assert not is_commit_sha("g" * 40)


def test_git_runner_timeout_is_mapped_to_git_error(monkeypatch: pytest.MonkeyPatch) -> None:
    def fake_run(*args: object, **kwargs: object) -> subprocess.CompletedProcess:
        raise subprocess.TimeoutExpired(cmd=["git"], timeout=0.001)

    monkeypatch.setattr(subprocess, "run", fake_run)
    runner = GitRunner(timeout=1.0)
    with pytest.raises(GitError) as exc_info:
        runner.run(["rev-parse", "HEAD"])
    assert exc_info.value.code is ErrorCode.GIT_TIMEOUT


def test_git_runner_rejects_negative_timeout() -> None:
    with pytest.raises(ValueError):
        GitRunner(timeout=-1)
