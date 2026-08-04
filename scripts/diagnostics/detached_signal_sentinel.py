"""RC3 diagnostics: signal sentinel with no product dependencies.

Runs ~15 seconds (AES_SENTINEL_DURATION override for tests), writes heartbeats
and records SIGINT/SIGBREAK if they arrive. Never imports AES code, never
invokes pytest, never calls os.kill, never queries WMI and never spawns
children.
"""

from __future__ import annotations

import json
import os
import pathlib
import signal
import sys
import time
import traceback
from datetime import datetime, timezone


def _iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


def _out_dir() -> pathlib.Path:
    raw = os.environ.get("AES_SENTINEL_OUTPUT")
    path = pathlib.Path(raw) if raw else pathlib.Path.cwd()
    path.mkdir(parents=True, exist_ok=True)
    return path


def _duration() -> float:
    return float(os.environ.get("AES_SENTINEL_DURATION", "15"))


_events_path: pathlib.Path | None = None
_exit_code_path: pathlib.Path | None = None


def _append_event(event: dict) -> None:
    if _events_path is None:
        return
    event.setdefault("timestamp", _iso())
    with _events_path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(event, ensure_ascii=False) + "\n")
        handle.flush()


def _write_exit_code(code: int) -> None:
    if _exit_code_path is not None:
        _exit_code_path.write_text(str(code), encoding="utf-8")


def _has_console() -> bool:
    try:
        import ctypes

        kernel32 = ctypes.WinDLL("kernel32")
        return bool(kernel32.GetConsoleWindow())
    except Exception:  # noqa: BLE001 - best effort
        return False


def handle_signal(signum, frame) -> None:
    """Record a control signal, then exit (never swallow and continue)."""
    name = {getattr(signal, "SIGINT", 2): "SIGINT", getattr(signal, "SIGBREAK", 21): "SIGBREAK"}.get(
        signum, str(signum)
    )
    _append_event(
        {
            "type": "signal",
            "signal_number": signum,
            "signal_name": name,
            "stack_summary": "".join(traceback.format_stack(frame)),
        }
    )
    _write_exit_code(2)
    sys.exit(2)


def classify_sentinel(
    *,
    exit_code: int,
    events: list[dict],
    completed: bool,
    min_heartbeats: int,
) -> str:
    if any(event.get("type") == "signal" for event in events):
        return "DETACHED_LAUNCHER_SIGNAL_ISOLATION_FAILED"
    heartbeats = [event for event in events if event.get("type") == "heartbeat"]
    if exit_code != 0 or not completed or len(heartbeats) < min_heartbeats:
        return "DETACHED_LAUNCHER_EVIDENCE_INSUFFICIENT"
    return "DETACHED_LAUNCHER_SIGNAL_ISOLATION_PASS"


def run_sentinel() -> int:
    global _events_path, _exit_code_path
    out = _out_dir()
    _events_path = out / "sentinel-events.jsonl"
    _exit_code_path = out / "sentinel-exit-code.txt"
    duration = _duration()

    started = time.time()
    startup = {
        "type": "startup",
        "pid": os.getpid(),
        "ppid": os.getppid(),
        "python_version": sys.version,
        "has_console": _has_console(),
        "sigint_handler": repr(signal.getsignal(signal.SIGINT)),
        "sigbreak_handler": repr(signal.getsignal(getattr(signal, "SIGBREAK", signal.SIGINT))),
        "duration_seconds": duration,
    }
    _append_event(startup)

    signal.signal(signal.SIGINT, handle_signal)
    if hasattr(signal, "SIGBREAK"):
        signal.signal(signal.SIGBREAK, handle_signal)

    seq = 0
    while time.time() - started < duration:
        _append_event({"type": "heartbeat", "seq": seq, "uptime": round(time.time() - started, 3)})
        seq += 1
        time.sleep(1)

    _append_event({"type": "completion", "seq": seq, "uptime": round(time.time() - started, 3)})
    status = {
        "pid": os.getpid(),
        "completed": True,
        "exit_code": 0,
        "duration_seconds": round(time.time() - started, 3),
        "heartbeat_count": seq,
    }
    (out / "sentinel-status.json").write_text(
        json.dumps(status, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    _write_exit_code(0)
    return 0


if __name__ == "__main__":
    raise SystemExit(run_sentinel())
