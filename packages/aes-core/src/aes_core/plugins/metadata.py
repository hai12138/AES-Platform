"""Plugin metadata contract."""

from __future__ import annotations

import re
from typing import Any

from pydantic import BaseModel, Field, field_validator

SEMVER_RE = re.compile(r"^[0-9]+\.[0-9]+\.[0-9]+$")


class PluginMetadata(BaseModel):
    name: str = Field(pattern=r"^[a-z0-9]+(-[a-z0-9]+)*$")
    version: str
    description: str = ""
    provides: list[str] = Field(default_factory=list)
    requires: list[str] = Field(default_factory=list)
    entry_point: str | None = None
    source: str | None = None

    @field_validator("version")
    @classmethod
    def _semver(cls, value: str) -> str:
        if not SEMVER_RE.match(value):
            raise ValueError(f"plugin version must be semantic (got {value!r})")
        return value


def metadata_from_mapping(data: dict[str, Any], *, source: str | None = None) -> PluginMetadata:
    return PluginMetadata(**{**data, "source": source})
