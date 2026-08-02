"""S8 cross-platform: newlines, BOM, reserved names, determinism."""

from __future__ import annotations

from pathlib import Path

from aes_inspector.scan.boundary import SecurityBoundary
from aes_inspector.scan.inventory import FileInventory
from aes_inspector.util import normalize_text
from tests.fixtures.project_helpers import build_audit_harness, write_project


def test_crlf_lf_inventory_consistent(tmp_path: Path) -> None:
    crlf = tmp_path / "crlf"
    crlf.mkdir()
    (crlf / "a.py").write_text("print(1)\r\n", encoding="utf-8", newline="")
    lf = tmp_path / "lf"
    lf.mkdir()
    (lf / "a.py").write_text("print(1)\n", encoding="utf-8", newline="")
    scan_crlf = FileInventory(SecurityBoundary(crlf)).scan()
    scan_lf = FileInventory(SecurityBoundary(lf)).scan()
    assert scan_crlf.files[0].fingerprint != scan_lf.files[0].fingerprint
    # Content is decoded consistently for detectors.
    assert "print(1)" in scan_crlf.content["a.py"]


def test_bom_handled() -> None:
    assert normalize_text("\ufeff上下文") == "上下文"


def test_windows_reserved_names_skipped(tmp_path: Path) -> None:
    project = tmp_path / "p"
    project.mkdir()
    (project / "CON.txt").write_text("x", encoding="utf-8")
    (project / "ok.py").write_text("y", encoding="utf-8")
    scan = FileInventory(SecurityBoundary(project)).scan()
    assert {entry.rel_path for entry in scan.files} == {"ok.py"}
    assert any(item["reason"] == "windows_reserved" for item in scan.skipped)


def test_audit_deterministic_across_runs(tmp_path: Path) -> None:
    harness = build_audit_harness(tmp_path)
    project = write_project(tmp_path / "p", {"agent.py": "while True:\n    pass\n"})
    first = harness["audit_service"].audit(root=project, user_profiles=["base-agent"])
    second = harness["audit_service"].audit(root=project, user_profiles=["base-agent"])
    assert first["audit_id"] == second["audit_id"]
    assert first["findings"] == second["findings"]
    harness["handle"].close()
