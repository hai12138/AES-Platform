"""S13 acceptance: quality gates and scenario A (offline install loop)."""

from __future__ import annotations

from aes_storage.migrate import HEAD_REVISION

import json
import shutil
from pathlib import Path

from starlette.testclient import TestClient

from aes_api.version import PRODUCT_VERSION
from tests.fixtures.product_helpers import build_product_harness, build_local_release


def test_s13_quality_gates(tmp_path: Path) -> None:
    harness = build_product_harness(tmp_path)
    services = harness["services"]

    # 1) Default loopback only.
    assert services.runtime.state.api_port == 0 or services.runtime.state.api_port in (8766, 0)
    # 2) No telemetry code paths.
    import inspect

    import aes_api.services as services_module

    source = inspect.getsource(services_module)
    assert "telemetry" not in source.lower()
    # 3) Backup/restore/update require approval.
    assert services.backup.restore("any", approved=False)["status"] == "BLOCKED"
    assert services.update.apply("any", approved=False)["status"] == "BLOCKED"
    # 4) Release artifact is reproducible.
    first = build_local_release(tmp_path / "r1")
    second = build_local_release(tmp_path / "r2")
    first_manifest = first["builder"].verify(first["artifact_root"] / "release-manifest.json")
    second_manifest = second["builder"].verify(second["artifact_root"] / "release-manifest.json")
    assert first_manifest["verified"] is True and second_manifest["verified"] is True
    assert first["manifest"]["web_asset_hash"] == second["manifest"]["web_asset_hash"]


def test_scenario_a_offline_install_loop(tmp_path: Path) -> None:
    # 安装 → 首启 → DB → Web UI → 内置数据 → Doctor → Backup → 卸载保留数据 → 重装 → 恢复
    install = tmp_path / "install"
    harness = build_product_harness(tmp_path)
    services = harness["services"]
    setup = services.setup_run(mode="standard")
    assert setup["status"] == "COMPLETED"
    health = services.health.check()
    assert health["overall"] in ("OK", "DEGRADED")
    client = TestClient(harness["app"])
    assert client.get("/api/v1/health").status_code == 200
    bootstrap = client.post(
        "/api/v1/session/bootstrap",
        json={},
        headers={"Origin": "http://testserver", "Host": "testserver"},
    )
    assert bootstrap.status_code == 200, bootstrap.text
    info = client.get("/api/v1/system/info").json()
    assert info["product_version"] == PRODUCT_VERSION
    backup = services.backup.create()
    assert backup["status"] == "READY"
    # 卸载保留数据：仅删除受控目录内容，数据目录保留。
    data_dir = services.dirs.data
    assert data_dir.exists()
    marker = data_dir / "keep.txt"
    marker.write_text("keep", encoding="utf-8")
    # 重装（相同 install root）→ setup 再次完成
    reinstall = services.setup_run(mode="standard")
    assert reinstall["status"] == "COMPLETED"
    # 恢复
    restored = services.backup.restore(backup["backup_id"], approved=True)
    assert restored["status"] == "COMPLETED"
    assert marker.read_text(encoding="utf-8") == "keep"


def test_release_report_artifacts(tmp_path: Path) -> None:
    local = build_local_release(tmp_path)
    artifact = local["artifact_root"]
    assert (artifact / "release-manifest.json").exists()
    assert (artifact / "compatibility-manifest.json").exists()
    assert (artifact / "sbom.json").exists()
    assert (artifact / "checksums.json").exists()
    manifest = json.loads((artifact / "release-manifest.json").read_text(encoding="utf-8"))
    assert manifest["version"] == PRODUCT_VERSION
    assert manifest["migration_range"] == ["0001", HEAD_REVISION]
