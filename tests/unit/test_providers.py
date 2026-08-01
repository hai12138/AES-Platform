"""Unit tests for the provider registry and interfaces."""

from __future__ import annotations

import pytest

from aes_core.errors import ErrorCode, ProviderError, ProviderUnavailableError
from aes_core.providers.base import (
    EmbeddingProvider,
    ProviderCapability,
    ProviderContext,
    SemanticReview,
    SemanticReviewProvider,
)
from aes_core.providers.registry import ProviderRegistry


class DummyEmbedding(EmbeddingProvider):
    name = "dummy-embed"

    def __init__(self) -> None:
        self.initialized = False
        self.closed = False

    def initialize(self, context: ProviderContext) -> None:
        self.initialized = True

    def close(self) -> None:
        self.closed = True

    def embed_texts(self, texts: list[str], *, batch_size: int = 32) -> list[list[float]]:
        return [[0.0] * 3 for _ in texts]

    def embed_query(self, query: str) -> list[float]:
        return [0.0] * 3


class DummySemanticReview(SemanticReviewProvider):
    name = "dummy-review"

    def initialize(self, context: ProviderContext) -> None:
        pass

    def close(self) -> None:
        pass

    def review(self, finding: dict) -> SemanticReview:
        return SemanticReview(
            finding_id=finding["finding_id"],
            opinion="opinion",
            confidence=0.5,
            rationale="rationale",
            provider_name=self.name,
        )


def test_register_get_available_and_lifecycle() -> None:
    registry = ProviderRegistry()
    embed = DummyEmbedding()
    review = DummySemanticReview()
    registry.register(embed)
    registry.register(review)
    assert registry.available(ProviderCapability.EMBEDDING) is True
    assert registry.available(ProviderCapability.EXTRACTION) is False
    assert registry.get(ProviderCapability.EMBEDDING) is embed
    registry.initialize_all(ProviderContext())
    assert embed.initialized is True
    registry.close_all()
    assert embed.closed is True
    registry.close_all()  # idempotent


def test_missing_provider_raises_unavailable() -> None:
    registry = ProviderRegistry()
    with pytest.raises(ProviderUnavailableError) as exc_info:
        registry.get(ProviderCapability.RERANKER)
    assert exc_info.value.code is ErrorCode.PROVIDER_UNAVAILABLE


def test_duplicate_provider_rejected() -> None:
    registry = ProviderRegistry()
    registry.register(DummyEmbedding())
    with pytest.raises(ProviderError):
        registry.register(DummyEmbedding())


def test_semantic_review_is_an_opinion_not_a_verdict() -> None:
    review = DummySemanticReview().review({"finding_id": "f-1"})
    assert review.opinion
    assert 0 <= review.confidence <= 1
