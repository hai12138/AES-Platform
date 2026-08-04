"""RC3 diagnostics: pytest execution record plugin.

Records the exact executed Node IDs and per-phase results through pytest hooks
so shard verification does not depend on JUnit classname/name reconstruction.

Required environment:
    AES_RC3_EXECUTION_OUTPUT_DIR=<output directory>

Loaded with: pytest -p rc3_pytest_execution_plugin
"""

from __future__ import annotations

import json
import os
import pathlib
import time


_state = {
    "out_dir": None,
    "collected": [],
    "results": [],
    "started_at": None,
    "finished_at": None,
}


def _output_dir() -> pathlib.Path:
    raw = os.environ.get("AES_RC3_EXECUTION_OUTPUT_DIR")
    if not raw:
        raise RuntimeError("AES_RC3_EXECUTION_OUTPUT_DIR is not set")
    path = pathlib.Path(raw)
    path.mkdir(parents=True, exist_ok=True)
    return path


def _atomic_write(path: pathlib.Path, content: str) -> None:
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(content, encoding="utf-8")
    os.replace(tmp, path)


def pytest_collection_finish(session) -> None:
    _state["out_dir"] = _output_dir()
    _state["collected"] = [item.nodeid for item in session.items]
    text = "\n".join(_state["collected"]) + ("\n" if _state["collected"] else "")
    _atomic_write(_state["out_dir"] / "collected-node-ids.txt", text)
    _state["started_at"] = time.time()


def pytest_runtest_logreport(report) -> None:
    if report.when in ("setup", "call", "teardown") and _state["out_dir"] is not None:
        entry = {
            "nodeid": report.nodeid,
            "when": report.when,
            "outcome": report.outcome,
            "duration": round(float(getattr(report, "duration", 0.0)), 6),
        }
        _state["results"].append(entry)
        line = json.dumps(entry, ensure_ascii=False) + "\n"
        log_path = _state["out_dir"] / "executed-results.jsonl"
        with log_path.open("a", encoding="utf-8") as handle:
            handle.write(line)
            handle.flush()


def pytest_sessionfinish(session, exitstatus) -> None:
    _state["finished_at"] = time.time()
    duration = 0.0
    if _state["started_at"] is not None and _state["finished_at"] is not None:
        duration = round(_state["finished_at"] - _state["started_at"], 3)
    summary = {
        "pytest_exit_code": int(exitstatus),
        "collected_node_count": len(_state["collected"]),
        "result_lines": len(_state["results"]),
        "duration_seconds": duration,
    }
    if _state["out_dir"] is not None:
        _atomic_write(
            _state["out_dir"] / "execution-summary.json",
            json.dumps(summary, ensure_ascii=False, indent=2),
        )
