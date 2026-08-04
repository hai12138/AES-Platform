"""RC3 diagnostics: case-result classifier (pure, testable).

Classification precedence:
    1. KeyboardInterrupt / SIGINT in output or exit code 2
       -> TEST_EXECUTION_INTERRUPTED
    2. plugin traceback in output OR missing/unparseable state file OR junit
       errors attributable to the state plugin
       -> DIAGNOSTIC_PLUGIN_FAILURE
    3. exit code 1 -> PRODUCT_TEST_FAILURE
    4. exit code 0 -> PASS
    5. anything else -> DIAGNOSTIC_RUNNER_FAILURE
"""

from __future__ import annotations

import json
import pathlib
import xml.etree.ElementTree as ET


def _read_text(path: pathlib.Path) -> str:
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def _state_file_valid(state_path: pathlib.Path | None) -> bool:
    if state_path is None or not state_path.exists():
        return False
    try:
        lines = state_path.read_text(encoding="utf-8").splitlines()
        if not lines:
            return False
        for line in lines:
            json.loads(line)
        return True
    except (OSError, ValueError):
        return False


def _junit_plugin_errors(junit_path: pathlib.Path | None) -> bool:
    """True if any JUnit error/failure message references the state plugin."""
    if junit_path is None or not junit_path.exists():
        return False
    try:
        tree = ET.parse(junit_path)
    except (ET.ParseError, OSError):
        return False
    for node in tree.iter():
        if node.tag in ("failure", "error"):
            message = node.get("message", "") + " " + (node.text or "")
            if "rc3_sequence_state_plugin" in message:
                return True
    return False


def classify_case(
    exit_code: int,
    stdout: str = "",
    stderr: str = "",
    state_path: pathlib.Path | None = None,
    junit_path: pathlib.Path | None = None,
) -> str:
    combined = stdout + "\n" + stderr
    if "KeyboardInterrupt" in combined or "SIGINT" in combined or exit_code == 2:
        return "TEST_EXECUTION_INTERRUPTED"
    if (
        "rc3_sequence_state_plugin.py" in combined
        or not _state_file_valid(state_path)
        or _junit_plugin_errors(junit_path)
    ):
        return "DIAGNOSTIC_PLUGIN_FAILURE"
    if exit_code == 1:
        return "PRODUCT_TEST_FAILURE"
    if exit_code == 0:
        return "PASS"
    return "DIAGNOSTIC_RUNNER_FAILURE"


def main() -> int:
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--exit", type=int, required=True)
    parser.add_argument("--stdout", default="")
    parser.add_argument("--stderr", default="")
    parser.add_argument("--state", default="")
    parser.add_argument("--junit", default="")
    args = parser.parse_args()
    result = classify_case(
        args.exit,
        stdout=_read_text(pathlib.Path(args.stdout)) if args.stdout else "",
        stderr=_read_text(pathlib.Path(args.stderr)) if args.stderr else "",
        state_path=pathlib.Path(args.state) if args.state else None,
        junit_path=pathlib.Path(args.junit) if args.junit else None,
    )
    print(result)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
