"""S7 embedding provider determinism and dimension handling."""

from __future__ import annotations

import pytest

from aes_core.errors import ProviderUnavailableError
from aes_core.errors import ErrorCode
from aes_core.providers import EmbeddingProvider, ProviderContext
from aes_knowledge.retrieval.embedding import (
    DeterministicEmbeddingProvider,
    embed_documents,
    embed_query_vector,
    resolve_embedding_meta,
)


def test_deterministic_embedding_stable_across_calls() -> None:
    provider = DeterministicEmbeddingProvider()
    first = provider.embed_query("混合检索")
    second = provider.embed_query("混合检索")
    assert first == second
    assert len(first) == 1024
    different = provider.embed_query("混合搜索")
    assert first != different


def test_lexical_similarity_positive_for_overlap() -> None:
    provider = DeterministicEmbeddingProvider()
    query = provider.embed_query("外部工具必须设置超时")
    doc = provider.embed_texts(["外部工具调用必须设置超时，避免挂起。"])
    unrelated = provider.embed_texts(["量子隧穿与煎蛋烹饪"])
    from aes_knowledge.retrieval.vector import _cosine

    assert _cosine(query, doc[0]) > _cosine(query, unrelated[0])


def test_embed_documents_no_provider_degrades() -> None:
    vectors, meta, warning = embed_documents(None, ["文本"])
    assert vectors is None and meta is None
    assert "not configured" in warning


class _BrokenEmbedder(EmbeddingProvider):
    name = "broken"

    def initialize(self, context: ProviderContext) -> None:
        return None

    def close(self) -> None:
        return None

    def embed_texts(self, texts: list[str], *, batch_size: int = 32) -> list[list[float]]:
        raise ProviderUnavailableError(ErrorCode.PROVIDER_UNAVAILABLE, "down")

    def embed_query(self, query: str) -> list[float]:
        raise ProviderUnavailableError(ErrorCode.PROVIDER_UNAVAILABLE, "down")


def test_embed_documents_provider_failure_degrades() -> None:
    vectors, _meta, warning = embed_documents(_BrokenEmbedder(), ["文本"])
    assert vectors is None
    assert "embedding failed" in warning


def test_dimension_mismatch_detected() -> None:
    class _Mixed(EmbeddingProvider):
        name = "mixed"

        def initialize(self, context: ProviderContext) -> None:
            return None

        def close(self) -> None:
            return None

        def embed_texts(
            self, texts: list[str], *, batch_size: int = 32
        ) -> list[list[float]]:
            return [[1.0, 0.0], [1.0]]

        def embed_query(self, query: str) -> list[float]:
            return [1.0, 0.0]

    vectors, _meta, warning = embed_documents(_Mixed(), ["a", "b"])
    assert vectors is None
    assert "dimension mismatch" in warning


def test_resolve_embedding_meta_probes_dimension() -> None:
    meta = resolve_embedding_meta(DeterministicEmbeddingProvider())
    assert meta is not None
    assert meta.dimension == 1024
    assert meta.provider == "deterministic"
    assert resolve_embedding_meta(None) is None


def test_embed_query_vector_degrades() -> None:
    vector, warning = embed_query_vector(_BrokenEmbedder(), "q")
    assert vector is None
    assert warning


def test_invalid_dimension_rejected() -> None:
    with pytest.raises(ValueError):
        DeterministicEmbeddingProvider(dimension=1)
