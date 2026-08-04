"""RC3 detached shard runner spec-builder tests (no pytest launch)."""

from __future__ import annotations

import importlib.util
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
DIAG_DIR = REPO_ROOT / "scripts" / "diagnostics"


def _load_module(name: str):
    spec = importlib.util.spec_from_file_location(name, DIAG_DIR / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    assert spec is not None and spec.loader is not None
    spec.loader.exec_module(module)
    return module


def test_shard_spec_uses_detached_protocol(tmp_path: Path) -> None:
    runner = _load_module("run_rc3_shard_detached")
    launcher = _load_module("launch_detached_windows")
    base_dir = tmp_path / "shards-r3"
    base_dir.mkdir(parents=True)
    (base_dir / "shard-1-files.txt").write_text(
        "tests/unit/test_a.py\ntests/unit/test_b.py\n", encoding="utf-8"
    )
    spec, spec_path = runner.build_shard_spec(
        shard_id=1,
        base_dir=base_dir,
        repo_root=REPO_ROOT,
        diag_dir=DIAG_DIR,
    )
    assert launcher.validate_launch_spec(spec) == []
    assert Path(spec["executable"]).is_absolute()
    assert spec["args"][0] == "run"
    assert spec["args"][1] == "pytest"
    assert "tests/unit/test_a.py" in spec["args"]
    assert "rc3_pytest_execution_plugin" in spec["args"]
    assert "rc3_sequence_state_plugin" in spec["args"]
    assert "--junitxml" in spec["args"]
    assert "--basetemp" in spec["args"]
    assert spec["stdin"] == "DEVNULL"
    assert "AES_RC3_EXECUTION_OUTPUT_DIR" in spec["environment"]
    assert "AES_RC3_SEQUENCE_STATE_OUTPUT" in spec["environment"]
    assert spec_path == base_dir / "shard-1" / "launch-spec.json"
    assert spec_path.exists()
