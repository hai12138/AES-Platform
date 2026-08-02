"""S8 security boundary and file inventory tests."""

from __future__ import annotations

import os
import threading
from pathlib import Path

import pytest

from aes_inspector.errors import ScanBoundaryError
from aes_inspector.scan.boundary import (
    ScanLimits,
    SecurityBoundary,
    is_windows_reserved,
    sensitive_kind,
)
from aes_inspector.scan.inventory import FileInventory


def test_boundary_rejects_non_directory(tmp_path: Path) -> None:
    (tmp_path / "file.txt").write_text("x", encoding="utf-8")
    with pytest.raises(ScanBoundaryError):
        SecurityBoundary(tmp_path / "file.txt")


def test_boundary_normalizes_and_resolves(tmp_path: Path) -> None:
    nested = tmp_path / "a" / "b"
    nested.mkdir(parents=True)
    boundary = SecurityBoundary(tmp_path / "a" / ".." / "a")
    assert boundary.root == tmp_path / "a"


def test_scan_lists_files_and_content(tmp_path: Path) -> None:
    (tmp_path / "x.py").write_text("print(1)\n", encoding="utf-8", newline="\n")
    (tmp_path / "sub").mkdir()
    (tmp_path / "sub" / "y.md").write_text("# hi\n", encoding="utf-8")
    result = FileInventory(SecurityBoundary(tmp_path)).scan()
    assert {entry.rel_path for entry in result.files} == {"x.py", "sub/y.md"}
    assert result.content["x.py"] == "print(1)\n"
    assert result.partial is False


def test_scan_ignores_gitignore_and_defaults(tmp_path: Path) -> None:
    (tmp_path / ".gitignore").write_text("secret.txt\nnode_modules/\n", encoding="utf-8")
    (tmp_path / "secret.txt").write_text("s", encoding="utf-8")
    (tmp_path / "node_modules").mkdir()
    (tmp_path / "node_modules" / "dep.js").write_text("x", encoding="utf-8")
    (tmp_path / "keep.py").write_text("y", encoding="utf-8")
    result = FileInventory(SecurityBoundary(tmp_path)).scan()
    rels = {entry.rel_path for entry in result.files}
    assert rels == {"keep.py", ".gitignore"}


def test_scan_limits_and_partial(tmp_path: Path) -> None:
    for index in range(5):
        (tmp_path / f"f{index}.py").write_text("x", encoding="utf-8")
    result = FileInventory(
        SecurityBoundary(tmp_path), ScanLimits(max_files=3)
    ).scan()
    assert len(result.files) == 3
    assert result.partial is True
    assert result.interrupt_reason == "max_files"


def test_scan_oversized_file_skipped(tmp_path: Path) -> None:
    (tmp_path / "big.bin").write_bytes(b"\x00" * 1024)
    (tmp_path / "ok.py").write_text("x", encoding="utf-8")
    result = FileInventory(
        SecurityBoundary(tmp_path), ScanLimits(max_file_bytes=512)
    ).scan()
    assert {entry.rel_path for entry in result.files} == {"ok.py"}
    assert any(item["reason"] == "max_file_bytes" for item in result.skipped)


def test_scan_cancel_event(tmp_path: Path) -> None:
    (tmp_path / "a.py").write_text("x", encoding="utf-8")
    (tmp_path / "b.py").write_text("y", encoding="utf-8")
    event = threading.Event()
    event.set()
    result = FileInventory(
        SecurityBoundary(tmp_path), cancel_event=event
    ).scan()
    assert result.partial is True
    assert result.interrupt_reason == "cancel requested"


def test_symlink_escape_skipped(tmp_path: Path) -> None:
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "secret.txt").write_text("s", encoding="utf-8")
    project = tmp_path / "project"
    project.mkdir()
    (project / "ok.py").write_text("x", encoding="utf-8")
    try:
        os.symlink(outside, project / "link")
    except (OSError, NotImplementedError):
        pytest.skip("symlink creation not permitted on this platform")
    result = FileInventory(SecurityBoundary(project)).scan()
    assert {entry.rel_path for entry in result.files} == {"ok.py"}
    assert any(item["reason"] == "symlink_escape" for item in result.skipped)


def test_sensitive_kind_detection() -> None:
    assert sensitive_kind(".env") == "env"
    assert sensitive_kind("id_rsa") == "private-key"
    assert sensitive_kind("config.py") == ""


def test_windows_reserved_names() -> None:
    assert is_windows_reserved("CON")
    assert is_windows_reserved("com1.txt")
    assert not is_windows_reserved("console.py")


def test_binary_and_invalid_utf8_flags(tmp_path: Path) -> None:
    (tmp_path / "blob.bin").write_bytes(b"\x00\x01\x02")
    (tmp_path / "bad.txt").write_bytes(b"\xff\xfe\x00")
    result = FileInventory(SecurityBoundary(tmp_path)).scan()
    by_path = {entry.rel_path: entry for entry in result.files}
    assert by_path["blob.bin"].is_binary is True
    assert by_path["bad.txt"].invalid_utf8 is True
    assert "blob.bin" not in result.content
