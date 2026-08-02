"""Reranker provider integration (optional; failure falls back to fusion)."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from aes_core.providers import ProviderContext, RerankerProvider
from aes_knowledge.retrieval.tokenizer import fts_query_tokens
from aes_knowledge.retrieval.util import semantic_normalize


@dataclass(frozen=True)
class RerankMeta:
    provider: str = ""
    model: str = ""
    applied: bool = False
    fallback_reason: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "provider": self.provider,
            "model": self.model,
            "applied": self.applied,
            "fallback_reason": self.fallback_reason,
        }


class DeterministicReranker(RerankerProvider):
    """Offline deterministic reranker: query-token overlap ordering."""

    @property
    def name(self) -> str:
        return "deterministic"

    def initialize(self, context: ProviderContext) -> None:
        return None

    def close(self) -> None:
        return None

    def rerank(
        self, query: str, documents: list[str], *, top_k: int | None = None
    ) -> list[tuple[int, float]]:
        query_tokens = {
            token.strip('"')
            for token in fts_query_tokens(query)
        }
        scored: list[tuple[int, float]] = []
        for index, document in enumerate(documents):
            norm = semantic_normalize(document)
            overlap = sum(1 for token in query_tokens if token and token in norm)
            scored.append((index, float(overlap)))
        scored.sort(key=lambda item: (item[1], -item[0]), reverse=True)
        if top_k is not None:
            scored = scored[:top_k]
        return scored


def rerank_documents(
    provider: RerankerProvider | None,
    query: str,
    documents: list[dict[str, Any]],
    *,
    top_k: int | None = None,
    max_documents: int = 100,
    max_chars: int = 8000,
) -> tuple[list[int] | None, RerankMeta]:
    """Rerank document dicts; deterministic fallback ordering on failure."""
    if provider is None:
        return None, RerankMeta(fallback_reason="reranker not configured")
    if len(documents) > max_documents:
        documents = documents[:max_documents]
    texts: list[str] = []
    for doc in documents:
        text = f"{doc.get('title', '')}\n{doc.get('body', '')}"
        texts.append(text[:max_chars])
    try:
        pairs = provider.rerank(query, texts, top_k=top_k)
        indices = [index for index, _score in pairs if index < len(documents)]
        if not indices:
            return None, RerankMeta(
                provider=getattr(provider, "name", "unknown"),
                fallback_reason="reranker returned empty result",
            )
        return indices, RerankMeta(
            provider=getattr(provider, "name", "unknown"),
            model=getattr(provider, "model_version", None) or "default",
            applied=True,
        )
    except Exception as exc:
        return None, RerankMeta(
            provider=getattr(provider, "name", "unknown"),
            fallback_reason=f"reranker failed ({exc}); fusion order kept",
        )
