"""S12 cross-platform path safety tests."""

from __future__ import annotations

from pathlib import Path

import pytest

from aes_migration.baseline import snapshot_hashes
from aes_migration.templates import render_template


def test_snapshot_hashes_excludes_ignored_dirs(tmp_path: Path) -> None:
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "a.py").write_text("x", encoding="utf-8")
    (tmp_path / ".venv").mkdir()
    (tmp_path / ".venv" / "lib.py").write_text("y", encoding="utf-8")
    (tmp_path / "__pycache__").mkdir()
    (tmp_path / "__pycache__" / "c.pyc").write_text("z", encoding="utf-8")
    manifest = snapshot_hashes(tmp_path)
    assert "src/a.py" in manifest
    assert ".venv/lib.py" not in manifest
    assert "__pycache__/c.pyc" not in manifest


def test_render_template_platform_stable() -> None:
    rendered = render_template(
        "path: {{project_id}}/src",
        {"project_id": "p1"},
    )
    assert rendered == "path: p1/src"
    with pytest.raises(ValueError):
        render_template("{{undefined}}", {})
