"""Resource resolution: remote, anchor, missing, escape safety."""

from __future__ import annotations

from pathlib import Path

from tests.unit.test_blocks import compile_text
from aes_book.compiler.resources import resolve_resources


def _resolve(text: str, files_dir: Path, manifest: dict[str, str] | None = None):
    file_result = compile_text(text)
    return resolve_resources(
        file_result,
        files_dir,
        manifest or {},
        external_repo_urls=set(),
    )


def test_remote_resource_never_downloaded(tmp_path: Path) -> None:
    resolved, diagnostics = _resolve(
        "![图](https://example.com/x.png) 和 [GitHub](https://github.com/bojieli/ai-agent-book)\n",
        tmp_path,
    )
    remote = [r for r in resolved if r.is_remote]
    assert remote
    assert all(r.target_type == "REMOTE" for r in remote)
    github = [r for r in resolved if r.kind == "EXTERNAL_REPOSITORY"]
    assert github
    assert github[0].meta["github"] == ("bojieli", "ai-agent-book", "")
    assert not (tmp_path / "x.png").exists()


def test_anchor_resource() -> None:
    resolved, _diagnostics = _resolve("[跳转](#section-1)\n", Path("."))
    assert resolved[0].target_type == "ANCHOR"


def test_missing_local_resource_warns() -> None:
    resolved, diagnostics = _resolve("![图](missing.png)\n", Path("."))
    assert resolved[0].target_type == "MISSING"
    assert resolved[0].exists is False
    assert any(d.code == "missing-resource" for d in diagnostics)


def test_path_escape_is_blocked(tmp_path: Path) -> None:
    resolved, diagnostics = _resolve("[逃逸](../../../etc/passwd)\n", tmp_path)
    assert resolved[0].target_type == "ESCAPE"
    assert resolved[0].inside_snapshot is False
    assert any(d.code == "resource-escape" for d in diagnostics)


def test_existing_local_resource(tmp_path: Path) -> None:
    (tmp_path / "img.png").write_bytes(b"png")
    resolved, _diagnostics = _resolve("![图](img.png)\n", tmp_path, manifest={"img.png": "h"})
    assert resolved[0].target_type == "LOCAL"
    assert resolved[0].exists is True
    assert resolved[0].inside_snapshot is True
