"""RC3 diagnostics: records the exact argv/cwd/executable received.

Used by the JSON argv transport smoke test. Writes to
``AES_ARGV_PROBE_OUTPUT`` and exits 0. No product dependencies.
"""

from __future__ import annotations

import json
import os
import sys


def main() -> int:
    out = os.environ.get("AES_ARGV_PROBE_OUTPUT")
    if not out:
        print("AES_ARGV_PROBE_OUTPUT is not set", file=sys.stderr)
        return 2
    payload = {
        "argv": list(sys.argv[1:]),
        "argv_full": list(sys.argv),
        "cwd": os.getcwd(),
        "executable": sys.executable,
        "exit_code": 0,
    }
    with open(out, "w", encoding="utf-8") as handle:
        json.dump(payload, handle, ensure_ascii=False, indent=2)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
