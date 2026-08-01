"""Integration tests for provider lifecycle with a runtime context."""

from __future__ import annotations

import pytest

from aes_core.config.runtime import RuntimeConfig
from aes_core.errors import ErrorCode, ProviderError
from aes_core.logging.structured import configure_logging
from aes_core.providers.base import EmbeddingProvider, ProviderContext
from aes_core.providers.registry import ProviderRegistry


class _Embed(EmbeddingProvider):
    name = "test-embed"

    def __init__(self, fail_init: bool = False) -> None:
        self.fail_init = fail_init
        self.initialized = False
        self.closed = False

    def initialize(self, context: ProviderContext) -> None:
        if self.fail_init:
            raise RuntimeError("init failed")
        self.initialized = True

    def close(self) -> None:
        self.closed = True

    def embed_texts(self, texts: list[str], *, batch_size: int = 32) -> list[list[float]]:
        return [[0.0] * 2 for _ in texts]

    def embed_query(self, query: str) -> list[float]:
        return [0.0] * 2


def test_initialize_with_config_and_logger() -> None:
    configure_logging(level="WARNING")
    config = RuntimeConfig()
    context = ProviderContext(config=config)
    registry = ProviderRegistry()
    provider = _Embed()
    registry.register(provider)
    registry.initialize_all(context)
    assert provider.initialized is True
    assert registry.get("embedding") is provider
    registry.close_all()
    assert provider.closed is True


def test_init_failure_reports_and_closes() -> None:
    registry = ProviderRegistry()
    failing = _Embed(fail_init=True)
    registry.register(failing)
    with pytest.raises(ProviderError) as exc_info:
        registry.initialize_all(ProviderContext())
    assert exc_info.value.code is ErrorCode.PROVIDER_INIT_FAILED
    assert failing.closed is True
