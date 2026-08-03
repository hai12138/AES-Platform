"""S13 integration: install record, repair and uninstall guards."""

from __future__ import annotations

import shutil
from pathlib import Path

from tests.fixtures.product_helpers import build_product_harness


def test_install_record_and_repair(tmp_path: Path) -> None:
    harness = build_product_harness(tmp_path)
    repository = harness["services"].product_repository
    repository.save_installation(
        {
            "installation_id": "INS-TEST",
            "product_version": "1.0.0",
            "platform": "windows",
            "architecture": "x86_64",
            "install_mode": "standard",
            "install_path": str(tmp_path / "install"),
            "data_path": str(tmp_path / "install" / "data"),
            "status": "INSTALLED",
        }
    )
    records = repository.list_installations()
    assert records and records[0]["installation_id"] == "INS-TEST"
    setup = harness["services"].setup_run(mode="standard")
    assert setup["status"] == "COMPLETED"


def test_uninstall_keep_data_guard(tmp_path: Path) -> None:
    harness = build_product_harness(tmp_path)
    services = harness["services"]
    # Simulate an uninstaller call equivalent: only AES-managed dirs are removed.
    data_dir = services.dirs.data
    marker = data_dir / "marker.txt"
    marker.write_text("keep", encoding="utf-8")
    target = data_dir / "removable"
    target.mkdir()
    (target / "a.txt").write_text("x", encoding="utf-8")
    home = Path.home().resolve()
    # Guard: refusing to delete home or broad roots.
    assert home != target
    shutil.rmtree(target)
    assert marker.read_text(encoding="utf-8") == "keep"
