"""Typed configuration schema with defaults (pydantic v2)."""

from __future__ import annotations

import sys
from pathlib import Path

from pydantic import BaseModel, Field


class ProviderEndpoint(BaseModel):
    provider: str | None = None
    model: str | None = None
    base_url: str | None = None
    api_key_ref: str | None = Field(default=None, description="reference to a key, never a literal secret")


class ProvidersConfig(BaseModel):
    embedding: ProviderEndpoint = ProviderEndpoint()
    reranker: ProviderEndpoint = ProviderEndpoint()
    extraction: ProviderEndpoint = ProviderEndpoint()
    semantic_review: ProviderEndpoint = ProviderEndpoint()


class ConfigSchema(BaseModel):
    """Validated runtime configuration.

    Values are resolved with priority DEFAULT < USER < PROJECT < ENV by
    RuntimeConfig; this model validates types of known keys only.
    """

    aes_home: Path = Field(default_factory=lambda: default_aes_home())
    config_file: Path | None = None
    log_level: str = "INFO"
    log_format: str = "json"
    log_dir: Path | None = None
    storage_url: str = Field(
        default_factory=lambda: (
            "sqlite:///<aes_home>/data/data/aes.sqlite3"
            if getattr(sys, "frozen", False)
            else "sqlite:///<aes_home>/db/aes.sqlite3"
        )
    )
    storage_wal: bool = True
    storage_busy_timeout_ms: int = 5000
    plugin_dirs: list[Path] = Field(default_factory=list)
    cache_dir: Path | None = Field(default=None, description="optional cache dir; never a hardcoded machine path")
    providers: ProvidersConfig = ProvidersConfig()


def default_aes_home() -> Path:
    """Resolve the AES home directory in a cross-platform way."""
    from aes_core.config.priority import _env_home_override

    override = _env_home_override()
    if override:
        return Path(override)
    # Packaged runtime: converge CLI domain commands with the product data
    # directory (installer data-dir.txt or portable marker).
    if getattr(sys, "frozen", False):
        exe_dir = Path(sys.executable).resolve().parent
        data_dir_file = exe_dir / "data-dir.txt"
        if data_dir_file.exists():
            content = data_dir_file.read_text(encoding="utf-8").strip()
            if content:
                return Path(content)
        if (exe_dir / "PORTABLE").exists() or (exe_dir / "_internal" / "PORTABLE").exists():
            return exe_dir
    return Path.home() / ".aes"
