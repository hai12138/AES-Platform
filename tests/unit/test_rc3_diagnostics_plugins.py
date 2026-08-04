"""RC3 diagnostics: pytest inventory/execution plugin tests."""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
DIAG_DIR = REPO_ROOT / "scripts" / "diagnostics"


def _env_with(**overrides: str) -> dict[str, str]:
    env = dict(os.environ)
    env["PYTHONPATH"] = str(DIAG_DIR) + os.pathsep + env.get("PYTHONPATH", "")
    for key, value in overrides.items():
        env[key] = str(value)
    return env


def _write_tests(root: Path, *, slow: bool = True) -> None:
    (root / "test_a.py").write_text(
        "def test_a1():\n    assert True\n\n\ndef test_a2():\n    assert 1 + 1 == 2\n",
        encoding="utf-8",
    )
    marker = "import pytest\n\n\n@pytest.mark.slow\n" if slow else ""
    (root / "test_b.py").write_text(
        marker + "def test_b1():\n    assert 'x' in 'xyz'\n",
        encoding="utf-8",
    )


def test_inventory_plugin_writes_real_node_ids(tmp_path: Path) -> None:
    _write_tests(tmp_path, slow=True)
    out = tmp_path / "inv-out"
    cmd = [
        sys.executable,
        "-m",
        "pytest",
        "--collect-only",
        "-p",
        "rc3_pytest_inventory_plugin",
        "-p",
        "no:cacheprovider",
        "-m",
        "not slow",
        "-o",
        "markers=slow:slow tests",
        "--basetemp",
        str(tmp_path / "bt"),
    ]
    result = subprocess.run(
        cmd,
        cwd=tmp_path,
        env=_env_with(AES_RC3_INVENTORY_OUTPUT_DIR=str(out)),
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert result.returncode == 0, result.stderr

    node_ids = (out / "all-node-ids.txt").read_text(encoding="utf-8").splitlines()
    assert len(node_ids) == 2
    assert node_ids[0].endswith("test_a.py::test_a1")
    assert node_ids[1].endswith("test_a.py::test_a2")
    deselected = (out / "deselected-node-ids.txt").read_text(encoding="utf-8").splitlines()
    assert len(deselected) == 1
    assert deselected[0].endswith("test_b.py::test_b1")
    files = (out / "all-test-files.txt").read_text(encoding="utf-8").splitlines()
    assert len(files) == 1
    assert files[0].endswith("test_a.py")
    counts = json.loads((out / "node-counts-by-file.json").read_text(encoding="utf-8"))
    assert len(counts) == 1
    assert sum(counts.values()) == 2

    inventory = json.loads((out / "inventory.json").read_text(encoding="utf-8"))
    assert inventory["selected_node_count"] == 2
    assert inventory["deselected_node_count"] == 1
    assert inventory["unique_node_count"] == 2
    assert inventory["duplicate_node_count"] == 0
    assert inventory["test_file_count"] == 1
    assert inventory["collection_errors"] == 0
    assert inventory["node_ids_sha256"] == hashlib.sha256(
        (out / "all-node-ids.txt").read_bytes()
    ).hexdigest()
    assert inventory["test_files_sha256"] == hashlib.sha256(
        (out / "all-test-files.txt").read_bytes()
    ).hexdigest()


def test_execution_plugin_records_results(tmp_path: Path) -> None:
    _write_tests(tmp_path, slow=False)
    out = tmp_path / "exec-out"
    cmd = [
        sys.executable,
        "-m",
        "pytest",
        "-p",
        "rc3_pytest_execution_plugin",
        "-p",
        "no:cacheprovider",
        "-q",
        "--basetemp",
        str(tmp_path / "bt2"),
    ]
    result = subprocess.run(
        cmd,
        cwd=tmp_path,
        env=_env_with(AES_RC3_EXECUTION_OUTPUT_DIR=str(out)),
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert result.returncode == 0, result.stderr

    collected = (out / "collected-node-ids.txt").read_text(encoding="utf-8").splitlines()
    assert len(collected) == 3
    leaves = [node.split("::", 1)[1] for node in collected]
    assert leaves == ["test_a1", "test_a2", "test_b1"]

    lines = (out / "executed-results.jsonl").read_text(encoding="utf-8").splitlines()
    events = [json.loads(line) for line in lines]
    calls = [event for event in events if event["when"] == "call"]
    assert [event["outcome"] for event in calls] == ["passed", "passed", "passed"]
    assert all(event["nodeid"] in collected for event in calls)
    assert all(isinstance(event["duration"], (int, float)) for event in calls)

    summary = json.loads((out / "execution-summary.json").read_text(encoding="utf-8"))
    assert summary["pytest_exit_code"] == 0
    assert summary["collected_node_count"] == 3
    assert summary["result_lines"] == len(lines)
