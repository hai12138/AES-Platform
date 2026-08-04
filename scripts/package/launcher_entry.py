"""AES Lab launcher entry point (PyInstaller onedir, windowed build).

This is the double-click target: it starts the local backend, opens the
browser and keeps running. It is built with ``console=False`` so no console
window flashes during startup; all diagnostics go to launcher.log/backend.log
and failures surface as a message box.
"""

from __future__ import annotations

import sys

from aes_api.launcher import main


if __name__ == "__main__":
    sys.exit(main())
