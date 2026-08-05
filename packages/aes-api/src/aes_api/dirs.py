"""Platform directory policy (S13 §14)."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path


_PATH_PATTERN = re.compile(r"(?i)(D:\\|C:\\Users|/Users/|/home/|/tmp/)")


@dataclass(frozen=True)
class ProductDirs:
    install: Path
    config: Path
    data: Path
    cache: Path
    logs: Path
    artifacts: Path
    backups: Path
    runtime: Path
    updates: Path
    temporary: Path
    mode: str = "standard"  # standard | portable | dev

    def ensure(self) -> None:
        for path in (
            self.config,
            self.data,
            self.cache,
            self.logs,
            self.artifacts,
            self.backups,
            self.runtime,
            self.updates,
            self.temporary,
        ):
            path.mkdir(parents=True, exist_ok=True)

    def redact(self, value: str) -> str:
        return _PATH_PATTERN.sub("[PATH]", value)

    @property
    def workspace(self) -> Path:
        """User workspace directory (sibling of the AES data dir).

        AES-generated projects (the experience demo, natural-language scaffold
        projects) are materialized here so they live OUTSIDE the AES data
        directory and can be imported and audited normally. Users may also
        place their own projects anywhere else on disk.
        """
        return self.data.parent / "workspace"


def resolve_dirs(
    *,
    install_root: str | Path,
    data_root: str | Path | None = None,
    mode: str = "standard",
) -> ProductDirs:
    install = Path(install_root).expanduser().resolve()
    if mode == "portable":
        data = Path(data_root or install / "data").expanduser().resolve()
    else:
        data = Path(data_root or install / "data").expanduser().resolve()
    return ProductDirs(
        install=install,
        config=data / "config",
        data=data / "data",
        cache=data / "cache",
        logs=data / "logs",
        artifacts=data / "artifacts",
        backups=data / "backups",
        runtime=data / "runtime",
        updates=data / "updates",
        temporary=data / "temporary",
        mode=mode,
    )
