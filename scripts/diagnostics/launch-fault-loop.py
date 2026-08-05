"""Detach the controlled-fault repair loop (Run B) from the shell.

Spawns run-reliable-fault-loop.py as a background process and returns
immediately; its stdout goes to fault-loop.log next to this file.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

DIAG = Path(__file__).resolve().parent
log = (DIAG / "fault-loop.log").open("w", encoding="utf-8")
cmd = [
    sys.executable, "-u", str(DIAG / "run-reliable-fault-loop.py"),
    str(sys.argv[1]) if len(sys.argv) > 1 else str(DIAG.parent.parent / ".reliable-gp5"),
]
proc = subprocess.Popen(cmd, stdout=log, stderr=subprocess.STDOUT, cwd=str(DIAG),
                        creationflags=getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0))
print(f"launched pid={proc.pid} log={log.name}")
