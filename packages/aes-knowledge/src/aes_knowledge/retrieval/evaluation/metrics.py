"""Deterministic retrieval metrics (Recall/MRR/nDCG/Citation/etc.)."""

from __future__ import annotations

import math
from statistics import median
from typing import Any

from aes_knowledge.retrieval.model.enums import AuthorityLevel
from aes_knowledge.retrieval.model.types import RetrievalCase, RetrievalMetrics


def recall_at_k(ranked: list[str], relevant: set[str], k: int) -> float:
    if not relevant:
        return 0.0
    hits = sum(1 for doc_id in ranked[:k] if doc_id in relevant)
    return hits / len(relevant)


def precision_at_k(ranked: list[str], relevant: set[str], k: int) -> float:
    if k == 0:
        return 0.0
    hits = sum(1 for doc_id in ranked[:k] if doc_id in relevant)
    return hits / min(k, len(ranked)) if ranked else 0.0


def mrr(ranked: list[str], relevant: set[str]) -> float:
    for rank, doc_id in enumerate(ranked, start=1):
        if doc_id in relevant:
            return 1.0 / rank
    return 0.0


def ndcg_at_k(
    ranked: list[str], grades: dict[str, int], k: int
) -> float:
    """nDCG@K over graded relevance (higher grade = more relevant)."""
    if not grades:
        return 0.0

    def dcg(items: list[tuple[int, int]]) -> float:
        return sum(
            (2 ** grade - 1) / math.log2(rank + 1)
            for rank, (_, grade) in enumerate(items, start=1)
        )

    actual = dcg(
        [
            (doc_id, int(grades.get(doc_id, 0)))
            for doc_id in ranked[:k]
        ]
    )
    ideal = sorted(grades.values(), reverse=True)
    ideal_items = list(enumerate(ideal, start=1))
    ideal_dcg = sum(
        (2 ** grade - 1) / math.log2(rank + 1)
        for rank, grade in ideal_items[:k]
    )
    if ideal_dcg == 0:
        return 0.0
    return actual / ideal_dcg


def hit_rate(ranked: list[str], relevant: set[str], k: int) -> float:
    return 1.0 if any(doc_id in relevant for doc_id in ranked[:k]) else 0.0


def evaluate_case(
    case: RetrievalCase,
    ranked_ids: list[str],
    *,
    top_k: int,
    result_docs: list[dict[str, Any]] | None = None,
    latency_ms: float = 0.0,
) -> dict[str, float]:
    """Per-case metric vector (all values 0..1 except latencies)."""
    result_docs = result_docs or []
    relevant = set(case.relevant_documents)
    forbidden = set(case.forbidden_documents)
    exact_ids = set(case.expected_exact_ids)
    expected_citations = set(case.expected_citations)
    forbidden_in_results = sum(1 for doc_id in ranked_ids[:top_k] if doc_id in forbidden)

    exact_ok = 1.0
    if exact_ids:
        exact_present = set(ranked_ids[:top_k]) & exact_ids
        exact_ok = 1.0 if exact_ids.issubset(exact_present) else 0.0

    filter_ok = 1.0 if forbidden_in_results == 0 else 0.0

    authority_ok = 1.0
    if case.expected_authority:
        expected_level = AuthorityLevel(case.expected_authority).rank
        top_docs = [doc for doc in result_docs[:top_k]]
        authority_ok = 1.0 if any(
            AuthorityLevel(doc.get("authority_level", "L0")).rank >= expected_level
            for doc in top_docs
        ) else 0.0

    citation_ok = 1.0
    citation_complete = 0.0
    if result_docs:
        citations = [
            doc.get("citation") for doc in result_docs[:top_k] if doc.get("citation")
        ]
        citation_complete = (
            sum(1 for citation in citations if citation.get("valid")) / len(citations)
            if citations
            else 0.0
        )
        if expected_citations:
            produced = {
                citation.get("entity_id", "")
                for citation in citations
                if citation.get("valid")
            }
            citation_ok = 1.0 if expected_citations.issubset(produced) else 0.0
        else:
            citation_ok = 1.0 if all(c.get("valid") for c in citations) else 0.0

    no_answer_ok = 1.0
    if not relevant:
        no_answer_ok = 1.0 if not ranked_ids[:top_k] else 0.0

    return {
        "recall_at_k": recall_at_k(ranked_ids, relevant, top_k),
        "precision_at_k": precision_at_k(ranked_ids, relevant, top_k),
        "mrr": mrr(ranked_ids, relevant),
        "ndcg_at_k": ndcg_at_k(ranked_ids, case.relevance_grades, top_k),
        "hit_rate": hit_rate(ranked_ids, relevant, top_k),
        "exact_lookup_accuracy": exact_ok,
        "filter_accuracy": filter_ok,
        "authority_ranking_accuracy": authority_ok,
        "citation_accuracy": citation_ok,
        "citation_completeness": citation_complete,
        "no_answer_accuracy": no_answer_ok,
        "forbidden_leakage": float(forbidden_in_results),
        "latency_ms": latency_ms,
    }


def aggregate_metrics(
    *,
    config_name: str,
    dataset_id: str,
    snapshot_id: str,
    top_k: int,
    per_case: list[dict[str, float]],
) -> RetrievalMetrics:
    """Average per-case metrics into one RetrievalMetrics record."""

    def mean(key: str) -> float:
        return sum(item[key] for item in per_case) / len(per_case) if per_case else 0.0

    latencies = sorted(item["latency_ms"] for item in per_case)
    p50 = median(latencies) if latencies else 0.0
    p95 = (
        latencies[min(len(latencies) - 1, int(math.ceil(0.95 * len(latencies)) - 1))]
        if latencies
        else 0.0
    )
    return RetrievalMetrics(
        config_name=config_name,
        dataset_id=dataset_id,
        snapshot_id=snapshot_id,
        top_k=top_k,
        recall_at_k=mean("recall_at_k"),
        precision_at_k=mean("precision_at_k"),
        mrr=mean("mrr"),
        ndcg_at_k=mean("ndcg_at_k"),
        hit_rate=mean("hit_rate"),
        exact_lookup_accuracy=mean("exact_lookup_accuracy"),
        filter_accuracy=mean("filter_accuracy"),
        authority_ranking_accuracy=mean("authority_ranking_accuracy"),
        citation_accuracy=mean("citation_accuracy"),
        citation_completeness=mean("citation_completeness"),
        no_answer_accuracy=mean("no_answer_accuracy"),
        forbidden_leakage=int(round(mean("forbidden_leakage"))),
        p50_latency_ms=p50,
        p95_latency_ms=p95,
        total_latency_ms=sum(item["latency_ms"] for item in per_case),
    )
