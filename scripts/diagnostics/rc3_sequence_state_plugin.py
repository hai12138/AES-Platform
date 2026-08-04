"""RC3 diagnostics: read-only per-test state recorder (no behavior change).

Records JSONL state before/after each of setup/call/teardown for every test.
It never registers signal handlers, never monkeypatches, never catches
KeyboardInterrupt and never alters pytest/fixture behavior.

Environment:
    AES_RC3_SEQUENCE_STATE_OUTPUT=<output jsonl path>
"""

from __future__ import annotations

import json
import multiprocessing
import os
import pathlib
import signal
import threading
from datetime import datetime, timezone

import pytest


def _log_path() -> pathlib.Path | None:
    raw = os.environ.get("AES_RC3_SEQUENCE_STATE_OUTPUT")
    if not raw:
        return None
    path = pathlib.Path(raw)
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def _safe(fn, field: str):
    """Best-effort read of a non-critical state field.

    Catches ordinary Exception only; KeyboardInterrupt/SystemExit (BaseException)
    propagate so they are never swallowed.
    """
    try:
        return fn()
    except Exception as exc:  # noqa: BLE001 - non-critical capture
        return {"capture_error": {"type": type(exc).__name__, "message": str(exc)}}


def _record(nodeid: str, phase: str, event: str) -> None:
    path = _log_path()
    if path is None:
        return

    sigint_handler = _safe(lambda: repr(signal.getsignal(signal.SIGINT)), "sigint_handler")
    threads = _safe(threading.enumerate, "active_threads")
    children = _safe(lambda: [p.pid for p in multiprocessing.active_children()], "children")
    pid = _safe(os.getpid, "pid")
    ppid = _safe(os.getppid, "ppid")
    cwd = _safe(os.getcwd, "cwd")

    key_capture_ok = not any(
        isinstance(value, dict) and "capture_error" in value
        for value in (sigint_handler, threads, children)
    )
    entry = {
        "timestamp": datetime.now(timezone.utc).isoformat(timespec="milliseconds"),
        "nodeid": nodeid,
        "phase": phase,
        "event": event,
        "pid": pid,
        "ppid": ppid,
        "sigint_handler": sigint_handler,
        "active_thread_count": len(threads) if isinstance(threads, list) else threads,
        "active_thread_names": [t.name for t in threads] if isinstance(threads, list) else threads,
        "multiprocessing_active_children": children,
        "cwd": cwd,
        "key_capture_ok": key_capture_ok,
    }
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(entry, ensure_ascii=False) + "\n")
        handle.flush()


@pytest.hookimpl(wrapper=True)
def pytest_runtest_setup(item):
    _record(item.nodeid, "setup", "before")
    yield
    _record(item.nodeid, "setup", "after")


@pytest.hookimpl(wrapper=True)
def pytest_runtest_call(item):
    _record(item.nodeid, "call", "before")
    yield
    _record(item.nodeid, "call", "after")


@pytest.hookimpl(wrapper=True)
def pytest_runtest_teardown(item):
    _record(item.nodeid, "teardown", "before")
    yield
    _record(item.nodeid, "teardown", "after")
