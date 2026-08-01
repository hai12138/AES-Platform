"""RuntimeConfig: layered merge with deterministic priority."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterator

from aes_core.config.model import ConfigSchema
from aes_core.config.priority import ConfigLayer, env_to_config_map
from aes_core.errors import ConfigError, ErrorCode
from aes_core.paths import resolve_within_root


@dataclass(frozen=True)
class ConfigSource:
    layer: ConfigLayer
    data: dict[str, Any]


def _deep_merge(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    merged = dict(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(merged.get(key), dict):
            merged[key] = _deep_merge(merged[key], value)
        else:
            merged[key] = value
    return merged


class RuntimeConfig:
    """Immutable-by-convention view over layered configuration.

    Priority (highest wins): ENV > PROJECT > USER > DEFAULT.
    """

    def __init__(self, sources: list[ConfigSource] | None = None) -> None:
        self._sources: list[ConfigSource] = list(sources or [])
        merged: dict[str, Any] = ConfigSchema().model_dump(mode="json", exclude_none=True)
        for source in sorted(self._sources, key=lambda s: s.layer):
            merged = _deep_merge(merged, source.data)
        merged = _deep_merge(merged, env_to_config_map())
        self._resolve_defaults(merged)
        self._data = merged
        try:
            self._schema = ConfigSchema.model_validate(self._data)
        except Exception as exc:  # pydantic ValidationError
            raise ConfigError(
                ErrorCode.CFG_INVALID,
                f"invalid configuration: {exc}",
                details={"error": str(exc)},
                cause=exc,
            ) from exc

    @classmethod
    def from_defaults(
        cls,
        *,
        user_file: Path | None = None,
        project_file: Path | None = None,
    ) -> "RuntimeConfig":
        sources: list[ConfigSource] = []
        for path, layer in ((user_file, ConfigLayer.USER), (project_file, ConfigLayer.PROJECT)):
            if path is not None and path.exists():
                sources.append(ConfigSource(layer, _load_yaml(path)))
        return cls(sources)

    def get(self, key: str, default: Any = None) -> Any:
        cursor: Any = self._data
        for part in key.split("."):
            if not isinstance(cursor, dict) or part not in cursor:
                return default
            cursor = cursor[part]
        return cursor

    def get_int(self, key: str, default: int = 0) -> int:
        return int(self.get(key, default))

    def get_bool(self, key: str, default: bool = False) -> bool:
        value = self.get(key, default)
        if isinstance(value, bool):
            return value
        return str(value).strip().lower() in {"1", "true", "yes", "on"}

    def get_path(self, key: str, *, base: Path | None = None) -> Path:
        raw = self.get(key)
        if raw is None:
            raise ConfigError(ErrorCode.CFG_INVALID, f"config key {key!r} has no value")
        path = Path(str(raw)).expanduser()
        if not path.is_absolute() and base is not None:
            path = resolve_within_root(base, path)
        return path

    def as_dict(self) -> dict[str, Any]:
        return dict(self._data)

    def snapshot(self) -> dict[str, Any]:
        """Deep-ish copy used by components; does not include secrets."""
        return self._without_secrets(dict(self._data))

    def iter_sources(self) -> Iterator[ConfigSource]:
        return iter(self._sources)

    @staticmethod
    def _resolve_defaults(data: dict[str, Any]) -> None:
        """Resolve template defaults that depend on the effective AES home."""
        storage_url = data.get("storage_url")
        aes_home = data.get("aes_home")
        if (
            isinstance(storage_url, str)
            and "<aes_home>" in storage_url
            and aes_home
        ):
            data["storage_url"] = storage_url.replace(
                "<aes_home>", Path(str(aes_home)).as_posix()
            )

    @staticmethod
    def _without_secrets(data: dict[str, Any]) -> dict[str, Any]:
        result: dict[str, Any] = {}
        for key, value in data.items():
            if any(token in key.lower() for token in ("api_key", "secret", "token", "password", "credential")):
                result[key] = "<redacted>"
            elif isinstance(value, dict):
                result[key] = RuntimeConfig._without_secrets(value)
            else:
                result[key] = value
        return result


def _load_yaml(path: Path) -> dict[str, Any]:
    import yaml

    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except Exception as exc:
        raise ConfigError(
            ErrorCode.CFG_PARSE,
            f"failed to parse config file {path}: {exc}",
            details={"path": str(path)},
            cause=exc,
        ) from exc
    if data is None:
        return {}
    if not isinstance(data, dict):
        raise ConfigError(ErrorCode.CFG_PARSE, f"config file {path} must contain a mapping")
    return data
