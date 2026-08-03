"""Stable Release Hardening: release documentation validator tests."""

from __future__ import annotations

from pathlib import Path

from aes_dev.validators.release_docs import validate_release_docs
from aes_dev.validators.release_docs import RELEASE_DOC_FILES


def _write(root: Path, rel: str, content: str) -> None:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def _minimal_readme() -> str:
    return (
        "# AES Lab 1.0.0\n\n"
        "what it is, features, platform, download, installer, portable, python, "
        "node, first, audit, coding agent, limitation, backup, uninstall.\n\n"
        "```text\n"
        "aes ui start\n"
        "```\n"
    )


def _write_all_docs(root: Path, extra: dict[str, str] | None = None) -> None:
    extra = extra or {}
    for rel in RELEASE_DOC_FILES:
        _write(root, rel, extra.get(rel, "AES Lab 1.0.0 文档。"))


def test_release_docs_ok_for_minimal_docs(tmp_path: Path) -> None:
    _write_all_docs(
        tmp_path,
        {"docs/getting-started/installation.md": "AES Lab 1.0.0 安装。\n\n```text\naes system health\n```\n"},
    )
    _write(tmp_path, "README.md", _minimal_readme())
    _write(tmp_path, "README.zh-CN.md", "AES Lab 1.0.0 是什么 功能 平台 下载 安装 便携 Python Node 首次 Audit Coding Agent 限制 备份 卸载")
    errors = validate_release_docs(tmp_path)
    assert errors == []


def test_release_docs_reports_missing_file(tmp_path: Path) -> None:
    errors = validate_release_docs(tmp_path)
    assert any("missing" in error for error in errors)


def test_release_docs_reports_unknown_command(tmp_path: Path) -> None:
    _write_all_docs(
        tmp_path,
        {
            "docs/getting-started/installation.md": (
                "AES Lab 1.0.0 安装。\n\n```text\naes ui definitely-not-a-command\n```\n"
            )
        },
    )
    _write(tmp_path, "README.md", _minimal_readme())
    _write(tmp_path, "README.zh-CN.md", "AES Lab 1.0.0 是什么 功能 平台 下载 安装 便携 Python Node 首次 Audit Coding Agent 限制 备份 卸载")
    errors = validate_release_docs(tmp_path)
    assert any("unknown CLI command" in error for error in errors)


def test_release_docs_reports_broken_link_and_anchor(tmp_path: Path) -> None:
    _write_all_docs(
        tmp_path,
        {
            "docs/getting-started/installation.md": (
                "AES Lab 1.0.0 安装。\n\n[missing](not-there.md)\n\n[bad anchor](#missing-heading)\n"
            )
        },
    )
    _write(tmp_path, "README.md", _minimal_readme())
    _write(tmp_path, "README.zh-CN.md", "AES Lab 1.0.0 是什么 功能 平台 下载 安装 便携 Python Node 首次 Audit Coding Agent 限制 备份 卸载")
    errors = validate_release_docs(tmp_path)
    assert any("broken link" in error for error in errors)
    assert any("broken anchor" in error for error in errors)


def test_release_docs_reports_absolute_path_and_asset_name(tmp_path: Path) -> None:
    _write_all_docs(
        tmp_path,
        {
            "docs/getting-started/installation.md": (
                "AES Lab 1.0.0 安装。下载 AES-Lab-9.9.9-win-x64-setup.exe，路径 C:\\Users\\x。"
            )
        },
    )
    _write(tmp_path, "README.md", _minimal_readme())
    _write(tmp_path, "README.zh-CN.md", "AES Lab 1.0.0 是什么 功能 平台 下载 安装 便携 Python Node 首次 Audit Coding Agent 限制 备份 卸载")
    errors = validate_release_docs(tmp_path)
    assert any("unknown release asset" in error for error in errors)
    assert any("absolute path" in error for error in errors)


def test_release_docs_reports_unbalanced_fences(tmp_path: Path) -> None:
    _write_all_docs(
        tmp_path,
        {"docs/getting-started/installation.md": "AES Lab 1.0.0 安装。\n\n```text\naes system health\n"},
    )
    _write(tmp_path, "README.md", _minimal_readme())
    _write(tmp_path, "README.zh-CN.md", "AES Lab 1.0.0 是什么 功能 平台 下载 安装 便携 Python Node 首次 Audit Coding Agent 限制 备份 卸载")
    errors = validate_release_docs(tmp_path)
    assert any("unbalanced code fences" in error for error in errors)
