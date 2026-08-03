"""S13 integration: offline setup, backup/restore, update apply/rollback."""

from __future__ import annotations

from pathlib import Path

from aes_api.storage.repository import ProductRepository
from tests.fixtures.product_helpers import (
    build_product_harness,
    make_fixture_release,
)


def test_offline_setup_flow(tmp_path: Path) -> None:
    harness = build_product_harness(tmp_path)
    status = harness["services"].setup_status()
    assert status["initialized"] is True
    run = harness["services"].setup_run(mode="standard")
    assert run["status"] == "COMPLETED"
    assert run["mode"] == "standard"
    health = harness["services"].health.check()
    assert health["overall"] in ("OK", "DEGRADED")
    assert any(
        c["component"] == "web_assets" and c["status"] in ("OK", "NOT_CONFIGURED")
        for c in health["checks"]
    )


def test_setup_seeds_standard_release(tmp_path: Path) -> None:
    harness = build_product_harness(tmp_path)
    services = harness["services"]
    run = services.setup_run(mode="standard")
    assert run["status"] == "COMPLETED"
    release = services.standards.repository.get_release("1.0.0")
    assert release is not None
    assert release.status.value == "RELEASED"
    rules = services.standards.repository.list_rules()
    assert len(rules) >= 8
    profiles = services.standards.repository.list_profiles()
    assert len(profiles) >= 10
    # Idempotent: a second setup run must not duplicate or fail.
    again = services.setup_run(mode="standard")
    assert again["status"] == "COMPLETED"


def test_backup_create_verify_restore(tmp_path: Path) -> None:
    harness = build_product_harness(tmp_path)
    services = harness["services"]
    backup = services.backup.create()
    assert backup["status"] == "READY"
    assert backup["database_integrity"] == "ok"
    assert services.backup.list()
    verified = services.backup.verify(backup["backup_id"])
    assert verified["verified"] is True
    blocked = services.backup.restore(backup["backup_id"], approved=False)
    assert blocked["status"] == "BLOCKED"
    planned = services.backup.restore(backup["backup_id"], approved=False, dry_run=True)
    assert planned["status"] == "PLANNED" and planned["dry_run"] is True
    restored = services.backup.restore(backup["backup_id"], approved=True)
    assert restored["status"] == "COMPLETED"
    assert restored["restore_id"].startswith("RST-")


def test_backup_verify_detects_corruption(tmp_path: Path) -> None:
    harness = build_product_harness(tmp_path)
    services = harness["services"]
    backup = services.backup.create()
    db_copy = services.dirs.backups / backup["backup_id"] / "aes.sqlite3"
    db_copy.write_bytes(b"corrupted")
    verified = services.backup.verify(backup["backup_id"])
    assert verified["verified"] is False
    assert verified["database_integrity"] == "corrupted"


def test_update_check_plan_apply_rollback(tmp_path: Path) -> None:
    harness = build_product_harness(tmp_path)
    services = harness["services"]
    source = make_fixture_release(tmp_path, version="1.0.1")
    check = services.update.check(source)
    assert check["status"] == "UPDATE_AVAILABLE"
    assert check["target_version"] == "1.0.1"
    plan = services.update.plan(source)
    assert plan["status"] == "PLANNED"
    assert plan["backup_required"] is True
    blocked = services.update.apply(source, approved=False)
    assert blocked["status"] == "BLOCKED"
    applied = services.update.apply(source, approved=True)
    assert applied["status"] == "COMPLETED"
    assert applied["run"]["backup_id"]
    rollback = services.update.rollback(approved=True)
    assert rollback["status"] == "COMPLETED"


def test_update_rejects_tampered_signature(tmp_path: Path) -> None:
    harness = build_product_harness(tmp_path)
    source = make_fixture_release(tmp_path, version="1.0.2", tamper_signature=True)
    check = harness["services"].update.check(source)
    assert check["status"] == "BLOCKED"
    assert "signature" in check["reason"]


def test_update_rejects_checksum_mismatch(tmp_path: Path) -> None:
    harness = build_product_harness(tmp_path)
    source = make_fixture_release(tmp_path, version="1.0.3")
    (source / "web" / "index.html").write_text("tampered", encoding="utf-8")
    applied = harness["services"].update.apply(source, approved=True)
    assert applied["status"] == "BLOCKED"
    assert "checksum" in applied["reason"]


def test_product_repository_persistence(tmp_path: Path) -> None:
    harness = build_product_harness(tmp_path)
    repository: ProductRepository = harness["services"].product_repository
    repository.save_product_setting("ui.language", "zh-CN", source="USER")
    settings = repository.list_product_settings()
    assert any(item["key"] == "ui.language" and item["value"] == "zh-CN" for item in settings)
    operation = harness["services"].operations.create(operation_type="setup")
    repository.save_operation(operation)
    assert repository.list_operations()
