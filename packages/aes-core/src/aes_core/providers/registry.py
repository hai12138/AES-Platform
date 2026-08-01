"""Provider registry and lifecycle."""

from __future__ import annotations

from aes_core.errors import ErrorCode, ProviderError, ProviderUnavailableError
from aes_core.providers.base import Provider, ProviderCapability, ProviderContext


class ProviderRegistry:
    """Registry of provider instances with lifecycle management."""

    def __init__(self) -> None:
        self._providers: list[Provider] = []
        self._closed: list[Provider] = []

    def register(self, provider: Provider) -> None:
        if any(existing.name == provider.name for existing in self._providers):
            raise ProviderError(ErrorCode.PROVIDER_NOT_FOUND, f"provider {provider.name!r} already registered")
        self._providers.append(provider)

    def all(self) -> list[Provider]:
        return list(self._providers)

    def available(self, capability: ProviderCapability | str) -> bool:
        capability = ProviderCapability(capability)
        return any(p.capability is capability and p.is_available() for p in self._providers)

    def get(self, capability: ProviderCapability | str, *, name: str | None = None) -> Provider:
        capability = ProviderCapability(capability)
        candidates = [p for p in self._providers if p.capability is capability]
        if name is not None:
            candidates = [p for p in candidates if p.name == name]
        if not candidates:
            raise ProviderUnavailableError(
                ErrorCode.PROVIDER_UNAVAILABLE,
                f"no available provider for capability {capability.value!r}",
                details={"capability": capability.value, "name": name},
            )
        return candidates[0]

    def initialize_all(self, context: ProviderContext) -> None:
        failed: list[str] = []
        for provider in self._providers:
            try:
                provider.initialize(context)
            except Exception as exc:
                failed.append(f"{provider.name}: {exc}")
                provider.close()
        if failed:
            raise ProviderError(
                ErrorCode.PROVIDER_INIT_FAILED,
                "one or more providers failed to initialize",
                details={"failures": failed},
            )

    def close_all(self) -> None:
        for provider in self._providers:
            if provider not in self._closed:
                try:
                    provider.close()
                finally:
                    self._closed.append(provider)
