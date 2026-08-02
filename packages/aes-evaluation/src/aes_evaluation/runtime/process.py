"""Safe subprocess execution: argv only, limits, process-tree cleanup."""

from __future__ import annotations

import os
import signal
import subprocess
import sys
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from aes_evaluation.errors import environment_blocked


@dataclass(frozen=True)
class ProcessResult:
    exit_code: int | None
    stdout: str
    stderr: str
    duration_ms: float
    timed_out: bool
    terminated: bool = False


def _terminate(proc: subprocess.Popen) -> None:
    terminate_process_tree(proc.pid)
    try:
        proc.kill()
    except Exception:
        pass


def terminate_process_tree(pid: int) -> None:
    if os.name == "nt":
        try:
            subprocess.run(
                ["taskkill", "/T", "/F", "/PID", str(pid)],
                capture_output=True,
                timeout=10,
                check=False,
            )
        except Exception:
            pass
    else:
        try:
            os.killpg(pid, signal.SIGKILL)
        except (ProcessLookupError, PermissionError):
            pass


def safe_run(
    argv: list[str],
    *,
    cwd: Path,
    env: dict[str, str] | None = None,
    timeout_seconds: int = 60,
    max_output_bytes: int = 1_000_000,
    input_text: str | None = None,
) -> ProcessResult:
    """Run argv without a shell; bounded output; tree cleanup on timeout."""
    if not argv:
        raise environment_blocked("empty command")
    for item in argv:
        if not isinstance(item, str):
            raise environment_blocked("command argv must be strings")
    creationflags = 0
    if os.name == "nt":
        creationflags = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
    started = time.perf_counter()
    try:
        proc = subprocess.Popen(
            argv,
            cwd=str(cwd),
            env=env,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            creationflags=creationflags,
            start_new_session=(os.name != "nt"),
            text=True,
            encoding="utf-8",
            errors="replace",
        )
    except (OSError, ValueError) as exc:
        return ProcessResult(
            exit_code=None,
            stdout="",
            stderr=f"spawn failed: {exc}",
            duration_ms=(time.perf_counter() - started) * 1000,
            timed_out=False,
        )
    stdout_chunks: list[str] = []
    stderr_chunks: list[str] = []
    out_limit = max_output_bytes
    done = threading.Event()

    def _reader(stream, chunks: list[str], limit: int) -> None:
        try:
            for line in iter(stream.readline, ""):
                chunks.append(line)
                if sum(len(c) for c in chunks) > limit:
                    chunks.append(f"\n[output truncated at {limit} bytes]\n")
                    break
        except Exception:
            pass
        finally:
            try:
                stream.close()
            except Exception:
                pass

    threads = [
        threading.Thread(target=_reader, args=(proc.stdout, stdout_chunks, out_limit), daemon=True),
        threading.Thread(target=_reader, args=(proc.stderr, stderr_chunks, out_limit), daemon=True),
    ]
    for thread in threads:
        thread.start()
    timed_out = False
    try:
        if input_text:
            try:
                proc.stdin.write(input_text)
                proc.stdin.flush()
            except (BrokenPipeError, OSError):
                pass
        try:
            proc.stdin.close()
        except Exception:
            pass
        proc.wait(timeout=timeout_seconds)
    except subprocess.TimeoutExpired:
        timed_out = True
        _terminate(proc)
        proc.wait(timeout=10)
    finally:
        done.set()
        for thread in threads:
            thread.join(timeout=10)
    duration_ms = (time.perf_counter() - started) * 1000
    return ProcessResult(
        exit_code=proc.returncode,
        stdout="".join(stdout_chunks),
        stderr="".join(stderr_chunks),
        duration_ms=duration_ms,
        timed_out=timed_out,
    )
