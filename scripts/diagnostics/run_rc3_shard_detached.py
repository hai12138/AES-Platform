"""RC3 detached shard runner (Python orchestrator).

Each shard launches pytest through launch_detached_windows.py with a JSON
Launch Spec. ``uv`` is used as the pytest host: ``uv.exe`` is a real process
that stays alive while pytest runs and forwards its exit code, so the runner
can wait on the launched process directly (no venv-shim PID ambiguity).

No product code is imported. Compatible with the detached protocol:
DETACHED_PROCESS | CREATE_BREAKAWAY_FROM_JOB | CREATE_DEFAULT_ERROR_MODE,
DEVNULL stdin, stdout/stderr to files, shell=False.
"""

from __future__ import annotations

import argparse
import ctypes
import json
import os
import pathlib
import shutil
import sys
import time
from ctypes import wintypes


def _repo_root() -> pathlib.Path:
    return pathlib.Path(__file__).resolve().parents[2]


def _atomic_write_json(path: pathlib.Path, payload: dict) -> None:
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, path)


def _read_lines(path: pathlib.Path) -> list[str]:
    if not path.exists():
        return []
    return [line.strip() for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _wait_process(pid: int) -> int:
    """Wait for a Windows process and return its exit code (no timeout)."""
    if pid <= 0:
        return -9999
    try:
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        SYNCHRONIZE = 0x00100000
        PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
        handle = kernel32.OpenProcess(SYNCHRONIZE | PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
        if not handle:
            return -9998
        kernel32.WaitForSingleObject(handle, 0xFFFFFFFF)
        code = wintypes.DWORD()
        ok = kernel32.GetExitCodeProcess(handle, ctypes.byref(code))
        kernel32.CloseHandle(handle)
        return int(code.value) if ok else -9997
    except Exception:  # noqa: BLE001 - diagnostics
        return -9996


def build_shard_spec(
    *,
    shard_id: int,
    base_dir: pathlib.Path,
    repo_root: pathlib.Path,
    diag_dir: pathlib.Path,
) -> tuple[dict, pathlib.Path]:
    """Build the JSON Launch Spec for one shard (testable, no side effects)."""
    shard_dir = base_dir / f"shard-{shard_id}"
    shard_dir.mkdir(parents=True, exist_ok=True)
    dash_files = base_dir / f"shard-{shard_id}-files.txt"
    files = _read_lines(dash_files)
    if not files:
        raise ValueError(f"shard-{shard_id}-files.txt empty or missing")

    uv_exe = shutil.which("uv")
    if not uv_exe:
        raise RuntimeError("uv not found on PATH")
    uv_exe = str(pathlib.Path(uv_exe).resolve())

    junit = shard_dir / "junit.xml"
    basetemp = shard_dir / "basetemp"
    stdout_file = shard_dir / "stdout.log"
    stderr_file = shard_dir / "stderr.log"
    state_file = shard_dir / "sequence-state.jsonl"
    results_file = shard_dir / "executed-results.jsonl"
    pythonpath = str(diag_dir) + os.pathsep + os.environ.get("PYTHONPATH", "")

    spec = {
        "schema_version": 1,
        "executable": uv_exe,
        "args": [
            "run",
            "pytest",
            *files,
            "-vv",
            "-s",
            "--full-trace",
            "-p",
            "no:cacheprovider",
            "-p",
            "rc3_pytest_execution_plugin",
            "-p",
            "rc3_sequence_state_plugin",
            "--junitxml",
            str(junit),
            "--basetemp",
            str(basetemp),
        ],
        "cwd": str(repo_root),
        "stdin": "DEVNULL",
        "stdout": str(stdout_file),
        "stderr": str(stderr_file),
        "environment": {
            "AES_RC3_EXECUTION_OUTPUT_DIR": str(shard_dir),
            "AES_RC3_SEQUENCE_STATE_OUTPUT": str(state_file),
            "PYTHONPATH": pythonpath,
        },
    }
    spec_path = shard_dir / "launch-spec.json"
    _atomic_write_json(spec_path, spec)
    return spec, spec_path


def run_shard(
    *,
    shard_id: int,
    base_dir: pathlib.Path,
    repo_root: pathlib.Path,
    diag_dir: pathlib.Path,
) -> int:
    shard_dir = base_dir / f"shard-{shard_id}"
    shard_dir.mkdir(parents=True, exist_ok=True)

    started_at = time.strftime("%Y-%m-%dT%H:%M:%S%z")
    _atomic_write_json(
        shard_dir / "status.json",
        {"status": "RUNNING", "shard_id": shard_id, "started_at": started_at},
    )
    _atomic_write_json(
        shard_dir / "progress.json",
        {"planned": 1, "completed": 0, "current_shard": shard_id, "completed_shards": []},
    )
    _atomic_write_json(
        shard_dir / "runner-started.json",
        {
            "runner_pid": os.getpid(),
            "shard_id": shard_id,
            "started_at": started_at,
        },
    )
    (shard_dir / "pid.txt").write_text(str(os.getpid()), encoding="utf-8")
    (shard_dir / "started-at.txt").write_text(started_at, encoding="utf-8")
    (shard_dir / "expected-node-ids.txt").write_text(
        "\n".join(_read_lines(base_dir / f"shard-{shard_id}-node-ids.txt")) + "\n",
        encoding="utf-8",
    )
    files = _read_lines(base_dir / f"shard-{shard_id}-files.txt")
    (shard_dir / "files.txt").write_text("\n".join(files) + "\n", encoding="utf-8")

    spec, spec_path = build_shard_spec(
        shard_id=shard_id,
        base_dir=base_dir,
        repo_root=repo_root,
        diag_dir=diag_dir,
    )

    import launch_detached_windows as launcher

    record = launcher.launch_from_spec(spec_path=spec_path, outdir=shard_dir)
    (shard_dir / "command.txt").write_text(
        " ".join([record.get("executable", ""), *record.get("args", [])]), encoding="utf-8"
    )
    _atomic_write_json(shard_dir / "launch-result.json", record)
    if record["classification"] != "LAUNCHED":
        _atomic_write_json(
            shard_dir / "status.json",
            {"status": record["classification"], "exit_code": None},
        )
        return 1

    popen_pid = int(record["popen_pid"])
    _atomic_write_json(
        shard_dir / "process-tree.json",
        {
            "root_pid": popen_pid,
            "descendants": record.get("descendant_process_tree", []),
        },
    )
    exit_code = _wait_process(popen_pid)
    completed_at = time.strftime("%Y-%m-%dT%H:%M:%S%z")
    (shard_dir / "completed-at.txt").write_text(completed_at, encoding="utf-8")
    _atomic_write_json(
        shard_dir / "progress.json",
        {"planned": 1, "completed": 1, "current_shard": shard_id, "completed_shards": [shard_id]},
    )
    _atomic_write_json(
        shard_dir / "status.json",
        {
            "status": "PASSED" if exit_code == 0 else ("INTERRUPTED" if exit_code == 2 else "FAILED"),
            "exit_code": exit_code,
            "popen_pid": popen_pid,
            "completed_at": completed_at,
        },
    )
    (shard_dir / "exit-code.txt").write_text(str(exit_code), encoding="utf-8")
    print(f"SHARD_{shard_id}_COMPLETED exit={exit_code}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--shard-id", type=int, required=True)
    parser.add_argument("--base-dir", default="")
    args = parser.parse_args()
    repo_root = _repo_root()
    base_dir = (
        pathlib.Path(args.base_dir).resolve()
        if args.base_dir
        else repo_root / "build" / "codex-runner" / "rc3-test-shards-r3"
    )
    return run_shard(
        shard_id=args.shard_id,
        base_dir=base_dir,
        repo_root=repo_root,
        diag_dir=repo_root / "scripts" / "diagnostics",
    )


if __name__ == "__main__":
    raise SystemExit(main())
