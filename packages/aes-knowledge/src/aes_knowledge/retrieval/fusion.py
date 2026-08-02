"""Reciprocal Rank Fusion (versioned, deterministic)."""

from __future__ import annotations

from typing import Iterable

from aes_knowledge.retrieval.version import FUSION_VERSION


def rrf(
    lists: Iterable[list[tuple[str, float]]],
    *,
    k: int = 60,
    weights: list[float] | None = None,
) -> list[tuple[str, float, dict[str, int]]]:
    """Fuse ranked lists into [(document_id, fused_score, source_ranks)].

    ``source_ranks`` keeps each input rank so the result is explainable.
    """
    scores: dict[str, float] = {}
    ranks: dict[str, dict[str, int]] = {}
    all_lists = list(lists)
    for list_index, ranked in enumerate(all_lists):
        weight = (weights[list_index] if weights else 1.0) or 1.0
        for rank, (document_id, _score) in enumerate(ranked, start=1):
            scores[document_id] = scores.get(document_id, 0.0) + weight / (k + rank)
            source = ranks.setdefault(document_id, {})
            source[f"list_{list_index}"] = rank
    fused = sorted(scores.items(), key=lambda item: item[1], reverse=True)
    return [(doc_id, score, ranks[doc_id]) for doc_id, score in fused]


def fusion_rank_sources(
    per_source_ranks: dict[str, int],
    *,
    source_names: list[str],
) -> dict[str, int]:
    """Map list indexes back to named sources for result records."""
    out: dict[str, int] = {}
    for source_name, index in zip(source_names, range(len(source_names))):
        rank = per_source_ranks.get(f"list_{index}")
        if rank is not None:
            out[source_name] = rank
    return out


__all__ = ["rrf", "fusion_rank_sources", "FUSION_VERSION"]
