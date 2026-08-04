"""RC3 diagnostics: detached Windows launcher (no console / no Job sharing).

Launches a target process with DETACHED_PROCESS | CREATE_BREAKAWAY_FROM_JOB |
CREATE_DEFAULT_ERROR_MODE via subprocess.Popen (never PowerShell
Start-Process). Records the current Job Object context read-only and writes an
atomic launch-result.json with the real child PID.

If CREATE_BREAKAWAY_FROM_JOB fails, classification is
BREAKAWAY_FROM_JOB_NOT_ALLOWED and there is no silent fallback.
"""

from __future__ import annotations

import argparse
import ctypes
import hashlib
import json
import os
import pathlib
import subprocess
import sys
import time
from ctypes import wintypes


DETACHED_PROCESS = getattr(subprocess, "DETACHED_PROCESS", 0x00000008)
CREATE_NEW_CONSOLE = getattr(subprocess, "CREATE_NEW_CONSOLE", 0x00000010)
CREATE_BREAKAWAY_FROM_JOB = getattr(subprocess, "CREATE_BREAKAWAY_FROM_JOB", 0x01000000)
CREATE_DEFAULT_ERROR_MODE = getattr(subprocess, "CREATE_DEFAULT_ERROR_MODE", 0x04000000)

CREATION_FLAGS = DETACHED_PROCESS | CREATE_BREAKAWAY_FROM_JOB | CREATE_DEFAULT_ERROR_MODE

JOB_OBJECT_BASIC_LIMIT_INFORMATION_CLASS = 2
JOB_OBJECT_LIMIT_BREAKAWAY_OK = 0x00002000
JOB_OBJECT_LIMIT_SILENT_BREAKAWAY_OK = 0x00001000
SUPPORTED_SPEC_SCHEMA = 1


class JOBOBJECT_BASIC_LIMIT_INFORMATION(ctypes.Structure):
    _fields_ = [
        ("PerProcessUserTimeLimit", ctypes.c_longlong),
        ("PerJobUserTimeLimit", ctypes.c_longlong),
        ("LimitFlags", wintypes.DWORD),
        ("MinimumWorkingSetSize", ctypes.c_size_t),
        ("MaximumWorkingSetSize", ctypes.c_size_t),
        ("ActiveProcessLimit", wintypes.DWORD),
        ("Affinity", ctypes.c_size_t),
        ("PriorityClass", wintypes.DWORD),
        ("SchedulingClass", wintypes.DWORD),
    ]


class PROCESSENTRY32(ctypes.Structure):
    _fields_ = [
        ("dwSize", wintypes.DWORD),
        ("cntUsage", wintypes.DWORD),
        ("th32ProcessID", wintypes.DWORD),
        ("th32DefaultHeapID", ctypes.c_void_p),
        ("th32ModuleID", wintypes.DWORD),
        ("cntThreads", wintypes.DWORD),
        ("th32ParentProcessID", wintypes.DWORD),
        ("pcPriClassBase", ctypes.c_long),
        ("dwFlags", wintypes.DWORD),
        ("szExeFile", ctypes.c_wchar * 260),
    ]


TH32CS_SNAPPROCESS = 0x00000002


def snapshot_descendants(root_pid: int, max_depth: int = 8) -> list[dict]:
    """Read-only Toolhelp snapshot of the descendant process tree."""
    try:
        kernel32 = ctypes.WinDLL("kernel32")
        snap = kernel32.CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0)
        if snap == -1 or not snap:
            return []
        entries: list[dict] = []
        pe = PROCESSENTRY32()
        pe.dwSize = ctypes.sizeof(PROCESSENTRY32)
        ok = kernel32.Process32First(snap, ctypes.byref(pe))
        while ok:
            entries.append(
                {
                    "pid": int(pe.th32ProcessID),
                    "ppid": int(pe.th32ParentProcessID),
                    "name": pe.szExeFile,
                }
            )
            ok = kernel32.Process32Next(snap, ctypes.byref(pe))
        kernel32.CloseHandle(snap)
    except Exception:  # noqa: BLE001 - best effort snapshot
        return []

    found: list[dict] = []
    seen: set[int] = set()
    queue: list[tuple[int, int]] = [(root_pid, 0)]
    while queue:
        pid, depth = queue.pop(0)
        if depth >= max_depth:
            continue
        for entry in entries:
            if entry["ppid"] == pid and entry["pid"] not in seen:
                seen.add(entry["pid"])
                found.append(entry)
                queue.append((entry["pid"], depth + 1))
    return found


def _atomic_write_json(path: pathlib.Path, payload: dict) -> None:
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, path)


def validate_launch_spec(spec: dict) -> list[str]:
    """Strong validation; returns a list of errors (empty means valid)."""
    errors: list[str] = []
    schema = spec.get("schema_version")
    if schema != SUPPORTED_SPEC_SCHEMA:
        errors.append(f"unsupported schema_version: {schema!r}")
    executable = spec.get("executable")
    if not isinstance(executable, str) or not executable:
        errors.append("executable missing or not a string")
    else:
        exe_path = pathlib.Path(executable)
        if not exe_path.is_absolute():
            errors.append("executable is not absolute")
        elif not exe_path.exists():
            errors.append("executable does not exist")
    args = spec.get("args")
    if not isinstance(args, list):
        errors.append("args missing or not an array")
    elif len(args) == 0:
        errors.append("args is empty")
    else:
        for index, item in enumerate(args):
            if not isinstance(item, str):
                errors.append(f"args[{index}] is not a string")
    cwd = spec.get("cwd")
    if not isinstance(cwd, str) or not cwd:
        errors.append("cwd missing or not a string")
    else:
        cwd_path = pathlib.Path(cwd)
        if not cwd_path.is_absolute():
            errors.append("cwd is not absolute")
        elif not cwd_path.is_dir():
            errors.append("cwd does not exist")
    for key in ("stdout", "stderr"):
        value = spec.get(key)
        if not isinstance(value, str) or not value:
            errors.append(f"{key} missing or not a string")
        elif not pathlib.Path(value).is_absolute():
            errors.append(f"{key} is not absolute")
    stdin = spec.get("stdin")
    if stdin != "DEVNULL":
        errors.append("stdin must be DEVNULL")
    return errors


def launch_from_spec(spec_path: pathlib.Path, outdir: pathlib.Path) -> dict:
    """Launch from a JSON Launch Spec; never falls back on validation failure."""
    outdir = pathlib.Path(outdir)
    outdir.mkdir(parents=True, exist_ok=True)
    job_context = check_job_context(outdir)

    spec_raw = spec_path.read_bytes()
    spec_sha256 = hashlib.sha256(spec_raw).hexdigest()
    spec = json.loads(spec_raw.decode("utf-8"))
    errors = validate_launch_spec(spec)

    record = {
        "classification": "INVALID_LAUNCH_SPEC",
        "spec_sha256": spec_sha256,
        "executable": spec.get("executable", ""),
        "args": spec.get("args", []),
        "cwd": spec.get("cwd", ""),
        "creationflags": CREATION_FLAGS,
        "popen_pid": 0,
        "launched_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "validation_errors": errors,
        "launcher_pid": os.getpid(),
        "job_context": job_context,
    }

    if errors:
        _atomic_write_json(outdir / "launch-result.json", record)
        return record

    executable = str(pathlib.Path(spec["executable"]).resolve())
    argv = [executable, *spec["args"]]
    cwd = str(pathlib.Path(spec["cwd"]).resolve())
    stdout_f = pathlib.Path(spec["stdout"]).open("wb")
    stderr_f = pathlib.Path(spec["stderr"]).open("wb")
    child_env = dict(os.environ)
    child_env.update({str(k): str(v) for k, v in spec.get("environment", {}).items()})

    try:
        proc = subprocess.Popen(
            argv,
            stdin=subprocess.DEVNULL,
            stdout=stdout_f,
            stderr=stderr_f,
            cwd=cwd,
            env=child_env,
            creationflags=CREATION_FLAGS,
            close_fds=True,
            shell=False,
        )
    except OSError as exc:
        record["classification"] = "BREAKAWAY_FROM_JOB_NOT_ALLOWED"
        record["error"] = {
            "exception_type": type(exc).__name__,
            "winerror": getattr(exc, "winerror", None),
            "message": str(exc),
        }
        _atomic_write_json(outdir / "launch-result.json", record)
        return record

    record["classification"] = "LAUNCHED"
    record["popen_pid"] = proc.pid
    record["args"] = argv
    record["actual_python_pid"] = None
    record["pytest_pid"] = None
    record["descendant_process_tree"] = snapshot_descendants(proc.pid)
    record.pop("validation_errors", None)
    _atomic_write_json(outdir / "launch-result.json", record)
    return record


def check_job_context(outdir: pathlib.Path) -> dict:
    """Read-only Job Object context of the current process."""
    result = {
        "pid": os.getpid(),
        "is_process_in_job": False,
        "query_succeeded": False,
        "breakaway_ok": None,
        "silent_breakaway_ok": None,
        "raw_limit_flags": None,
        "error_code": None,
    }
    try:
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        current = kernel32.GetCurrentProcess()
        in_job = wintypes.BOOL()
        ok = kernel32.IsProcessInJob(current, None, ctypes.byref(in_job))
        result["is_process_in_job"] = bool(in_job.value) if ok else False
        if ok:
            info = JOBOBJECT_BASIC_LIMIT_INFORMATION()
            qok = kernel32.QueryInformationJobObject(
                None,
                JOB_OBJECT_BASIC_LIMIT_INFORMATION_CLASS,
                ctypes.byref(info),
                ctypes.sizeof(info),
                None,
            )
            if qok:
                result["query_succeeded"] = True
                result["raw_limit_flags"] = int(info.LimitFlags)
                result["breakaway_ok"] = bool(info.LimitFlags & JOB_OBJECT_LIMIT_BREAKAWAY_OK)
                result["silent_breakaway_ok"] = bool(
                    info.LimitFlags & JOB_OBJECT_LIMIT_SILENT_BREAKAWAY_OK
                )
            else:
                result["error_code"] = ctypes.get_last_error()
        else:
            result["error_code"] = ctypes.get_last_error()
    except Exception as exc:  # noqa: BLE001 - read-only diagnostics
        result["error_code"] = getattr(exc, "winerror", None) or str(exc)
    _atomic_write_json(outdir / "job-context.json", result)
    return result


def launch(
    *,
    executable: pathlib.Path,
    args: list[str],
    outdir: pathlib.Path,
    log_prefix: str = "sentinel",
    stdout_path: pathlib.Path | None = None,
    stderr_path: pathlib.Path | None = None,
) -> dict:
    """Launch a detached child; never waits; returns the launch record."""
    outdir = pathlib.Path(outdir)
    outdir.mkdir(parents=True, exist_ok=True)
    job_context = check_job_context(outdir)

    stdout_file = stdout_path if stdout_path is not None else outdir / f"{log_prefix}-stdout.log"
    stderr_file = stderr_path if stderr_path is not None else outdir / f"{log_prefix}-stderr.log"
    stdout_f = pathlib.Path(stdout_file).open("wb")
    stderr_f = pathlib.Path(stderr_file).open("wb")
    command = [str(pathlib.Path(executable).resolve()), *args]
    cwd = str(pathlib.Path.cwd().resolve())

    record = {
        "classification": "LAUNCHED",
        "pid": None,
        "launcher_pid": os.getpid(),
        "popen_pid": None,
        "actual_python_pid": None,
        "pytest_pid": None,
        "descendant_process_tree": [],
        "executable": command[0],
        "args": args[1:] if args else [],
        "creationflags": CREATION_FLAGS,
        "creationflags_breakdown": {
            "DETACHED_PROCESS": bool(CREATION_FLAGS & DETACHED_PROCESS),
            "CREATE_BREAKAWAY_FROM_JOB": bool(CREATION_FLAGS & CREATE_BREAKAWAY_FROM_JOB),
            "CREATE_DEFAULT_ERROR_MODE": bool(CREATION_FLAGS & CREATE_DEFAULT_ERROR_MODE),
            "CREATE_NEW_CONSOLE": bool(CREATION_FLAGS & CREATE_NEW_CONSOLE),
        },
        "job_context": job_context,
    }

    try:
        proc = subprocess.Popen(
            command,
            stdin=subprocess.DEVNULL,
            stdout=stdout_f,
            stderr=stderr_f,
            creationflags=CREATION_FLAGS,
            close_fds=True,
            shell=False,
            cwd=cwd,
        )
    except OSError as exc:
        record["classification"] = "BREAKAWAY_FROM_JOB_NOT_ALLOWED"
        record["error"] = {
            "exception_type": type(exc).__name__,
            "winerror": getattr(exc, "winerror", None),
            "message": str(exc),
        }
        # No silent fallback: never retry without CREATE_BREAKAWAY_FROM_JOB.
        _atomic_write_json(outdir / "launch-result.json", record)
        return record
    finally:
        # Do not close the child's inherited log handles here.
        pass

    record["pid"] = proc.pid
    record["popen_pid"] = proc.pid
    record["descendant_process_tree"] = snapshot_descendants(proc.pid)
    _atomic_write_json(outdir / "launch-result.json", record)
    return record


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--spec-file", default="")
    parser.add_argument("--executable", default="")
    parser.add_argument("--args", nargs="*", default=[])
    parser.add_argument("--outdir", default="")
    parser.add_argument("--log-prefix", default="sentinel")
    parser.add_argument("--stdout", default="")
    parser.add_argument("--stderr", default="")
    args = parser.parse_args()
    if args.spec_file:
        outdir = pathlib.Path(args.outdir) if args.outdir else pathlib.Path(args.spec_file).parent
        record = launch_from_spec(
            spec_path=pathlib.Path(args.spec_file),
            outdir=outdir,
        )
        _print_console_summary(record, outdir)
        return 0
    if not args.executable:
        parser.error("either --spec-file or --executable is required")
    if not args.outdir:
        parser.error("--outdir is required when --executable is used")
    record = launch(
        executable=pathlib.Path(args.executable),
        args=args.args,
        outdir=pathlib.Path(args.outdir),
        log_prefix=args.log_prefix,
        stdout_path=pathlib.Path(args.stdout) if args.stdout else None,
        stderr_path=pathlib.Path(args.stderr) if args.stderr else None,
    )
    _print_console_summary(record, pathlib.Path(args.outdir))
    return 0


def _print_console_summary(record: dict, outdir: pathlib.Path) -> None:
    """ASCII-safe console summary (GBK/any codepage compatible).

    The full JSON remains on disk in launch-result.json; the console output is
    intentionally minimal so encoding of the user's console codepage can never
    crash the launcher after a successful launch.
    """
    classification = record.get("classification", "UNKNOWN")
    pid = record.get("popen_pid") or record.get("pid") or ""
    print("LAUNCHED" if classification == "LAUNCHED" else classification)
    print(f"PID={pid}")
    print(f"RESULT_FILE={outdir / 'launch-result.json'}")


if __name__ == "__main__":
    raise SystemExit(main())
