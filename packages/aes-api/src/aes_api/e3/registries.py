"""S13 E3 registries: agent hosts, model providers, provider profiles."""

from __future__ import annotations

from typing import Any

from aes_api.e3.contracts import AgentHostAdapter, ModelProviderAdapter, ProviderProfile


class _Enableable:
    """Shared enable/disable tracking for code-registered adapters.

    Adapters are registered enabled by default; the registries keep the
    in-memory switch so a plugin/entry-point registry can later take over.
    """

    def __init__(self) -> None:
        self._disabled: set[str] = set()

    def enable(self, key: str) -> None:
        self._disabled.discard(key)

    def disable(self, key: str) -> None:
        self._disabled.add(key)

    def is_enabled(self, key: str) -> bool:
        return key not in self._disabled


class AgentHostRegistry(_Enableable):
    def __init__(self) -> None:
        super().__init__()
        self._adapters: dict[str, AgentHostAdapter] = {}

    def register(self, adapter: AgentHostAdapter) -> None:
        self._adapters[adapter.host_type] = adapter

    def get(self, host_type: str) -> AgentHostAdapter:
        if host_type not in self._adapters:
            raise KeyError(f"unknown agent host: {host_type}")
        return self._adapters[host_type]

    def list(self) -> list[dict[str, Any]]:
        return [
            {
                "host_type": adapter.host_type,
                "enabled": self.is_enabled(adapter.host_type),
                "capabilities": adapter.capabilities().to_dict(),
            }
            for adapter in self._adapters.values()
        ]

    def has(self, host_type: str) -> bool:
        return host_type in self._adapters


class ModelProviderRegistry(_Enableable):
    def __init__(self) -> None:
        super().__init__()
        self._adapters: dict[str, ModelProviderAdapter] = {}

    def register(self, adapter: ModelProviderAdapter) -> None:
        self._adapters[adapter.provider_type] = adapter

    def get(self, provider_type: str) -> ModelProviderAdapter:
        if provider_type not in self._adapters:
            raise KeyError(f"unknown provider adapter: {provider_type}")
        return self._adapters[provider_type]

    def list(self) -> list[dict[str, Any]]:
        return [
            {
                "provider_type": adapter.provider_type,
                "enabled": self.is_enabled(adapter.provider_type),
                "capabilities": adapter.capabilities().to_dict(),
            }
            for adapter in self._adapters.values()
        ]

    def has(self, provider_type: str) -> bool:
        return provider_type in self._adapters


class ProviderProfileRegistry:
    def __init__(self) -> None:
        self._profiles: dict[str, ProviderProfile] = {}

    def register(self, profile: ProviderProfile) -> None:
        self._profiles[profile.profile_id] = profile

    def get(self, profile_id: str) -> ProviderProfile:
        if profile_id not in self._profiles:
            raise KeyError(f"unknown provider profile: {profile_id}")
        return self._profiles[profile_id]

    def list(self) -> list[dict[str, Any]]:
        return [profile.to_dict() for profile in self._profiles.values()]

    def has(self, profile_id: str) -> bool:
        return profile_id in self._profiles
