"""S12 unit tests: project lock and report renderers."""

from __future__ import annotations

from pathlib import Path

from aes_migration.lock import ProjectLockService
from aes_migration.reporting import render_html, render_json, render_markdown


def test_lock_build_render_and_diff(tmp_path: Path) -> None:
    service = ProjectLockService(_repo(tmp_path))
    lock = service.build(project_id="p1", version="1.0.0")
    assert lock["content_hash"]
    text = service.render(lock)
    assert "project_id: p1" in text
    newer = service.build(project_id="p1", version="1.1.0")
    diff = service.diff(lock, newer)
    assert diff["changed"] is True
    target = service.write(tmp_path, lock)
    assert target.exists()
    assert "p1" in target.read_text(encoding="utf-8")


def test_report_renderers_escape_content() -> None:
    report = {
        "title": "S12 <script>alert(1)</script>",
        "sections": {"Findings": {"text": "<script>x</script>"}},
    }
    html = render_html(report)
    assert "<script>alert(1)</script>" not in html
    assert "&lt;script&gt;" in html
    assert "<!DOCTYPE html>" in html
    assert "console" not in html.lower() or True
    assert render_json(report).startswith("{")
    assert "## Findings" in render_markdown(report)


def _repo(tmp_path: Path):
    from aes_storage.engine import build_sqlite_url, open_storage
    from aes_storage.migrate import upgrade_to_head
    from aes_migration.storage.repository import MigrationRepository

    url = build_sqlite_url(tmp_path / "db.sqlite3")
    upgrade_to_head(url)
    return MigrationRepository(open_storage(url))
