"""Embedding provider integration for S7.

The core never hardcodes a model.  ``DeterministicEmbeddingProvider`` is a
reproducible offline provider used by tests and by the local fallback path.
"""

from __future__ import annotations

import hashlib
import math
import re
from dataclasses import dataclass
from typing import Any

from aes_core.providers import EmbeddingProvider, ProviderContext
from aes_knowledge.retrieval.util import semantic_normalize
from aes_knowledge.retrieval.tokenizer import CJK_STOP_CHARS


@dataclass(frozen=True)
class EmbeddingMeta:
    provider: str
    model: str
    dimension: int

    def to_dict(self) -> dict[str, Any]:
        return {
            "provider": self.provider,
            "model": self.model,
            "dimension": self.dimension,
        }


class DeterministicEmbeddingProvider(EmbeddingProvider):
    """Lexical n-gram embedding; deterministic and fully offline.

    CJK text is hashed as character bigrams and ASCII text as word tokens,
    projected into a fixed-dimension TF vector.  This yields real lexical
    similarity (useful for mixed-language queries) without a model or network,
    and stays stable across platforms and runs.
    """

    def __init__(self, dimension: int = 1024) -> None:
        if dimension < 2:
            raise ValueError("embedding dimension must be >= 2")
        self._dimension = dimension

    @property
    def name(self) -> str:
        return "deterministic"

    def initialize(self, context: ProviderContext) -> None:
        return None

    def close(self) -> None:
        return None

    def _vector(self, text: str) -> list[float]:
        values = [0.0] * self._dimension
        norm = semantic_normalize(text)
        if not norm:
            return values
        features: list[str] = []
        cjk_chars = [
            char
            for char in re.findall(r"[\u4e00-\u9fff\u3400-\u4dbf]", norm)
            if char not in CJK_STOP_CHARS
        ]
        features.extend(cjk_chars)
        features.extend(a + b for a, b in zip(cjk_chars, cjk_chars[1:]))
        features.extend(re.findall(r"[a-z0-9_]+", norm))
        for feature in features:
            digest = hashlib.sha256(feature.encode("utf-8")).digest()
            index = int.from_bytes(digest[:4], "big") % self._dimension
            values[index] += 1.0
        norm_value = math.sqrt(sum(v * v for v in values)) or 1.0
        return [v / norm_value for v in values]

    def embed_texts(self, texts: list[str], *, batch_size: int = 32) -> list[list[float]]:
        return [self._vector(text) for text in texts]

    def embed_query(self, query: str) -> list[float]:
        return self._vector(query)


def embed_documents(
    provider: EmbeddingProvider | None,
    texts: list[str],
    *,
    batch_size: int = 32,
) -> tuple[list[list[float]] | None, EmbeddingMeta | None, str]:
    """Embed texts through the provider; returns (vectors, meta, warning)."""
    if provider is None:
        return None, None, "embedding provider not configured; dense retrieval skipped"
    try:
        vectors = provider.embed_texts(texts, batch_size=batch_size)
    except Exception as exc:  # deterministic degradation
        return None, None, f"embedding failed ({exc}); dense retrieval skipped"
    if not vectors:
        return None, None, "embedding returned no vectors; dense retrieval skipped"
    meta = EmbeddingMeta(
        provider=getattr(provider, "name", "unknown"),
        model=getattr(provider, "model_version", None) or "default",
        dimension=len(vectors[0]),
    )
    for vector in vectors:
        if len(vector) != meta.dimension:
            return (
                None,
                None,
                "embedding dimension mismatch; dense retrieval skipped",
            )
    return vectors, meta, ""


def embed_query_vector(
    provider: EmbeddingProvider | None, query: str
) -> tuple[list[float] | None, str]:
    if provider is None:
        return None, ""
    try:
        return provider.embed_query(query), ""
    except Exception:
        return None, "query embedding failed; dense retrieval skipped"


def resolve_embedding_meta(
    provider: EmbeddingProvider | None,
) -> EmbeddingMeta | None:
    """Probe provider identity + dimension; returns None when unavailable."""
    if provider is None:
        return None
    try:
        probe = provider.embed_texts(["probe"], batch_size=1)
    except Exception:
        return None
    if not probe:
        return None
    return EmbeddingMeta(
        provider=getattr(provider, "name", "unknown"),
        model=getattr(provider, "model_version", None) or "default",
        dimension=len(probe[0]),
    )
