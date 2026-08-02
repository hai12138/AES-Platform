"""S7 evaluation metric determinism."""

from __future__ import annotations

from aes_knowledge.retrieval.evaluation.metrics import (
    hit_rate,
    mrr,
    ndcg_at_k,
    precision_at_k,
    recall_at_k,
)


def test_recall_precision_mrr() -> None:
    ranked = ["a", "b", "c", "d"]
    relevant = {"b", "d"}
    assert recall_at_k(ranked, relevant, 2) == 0.5
    assert recall_at_k(ranked, relevant, 4) == 1.0
    assert precision_at_k(ranked, relevant, 2) == 0.5
    assert mrr(ranked, relevant) == 0.5
    assert hit_rate(ranked, relevant, 1) == 0.0
    assert hit_rate(ranked, relevant, 2) == 1.0


def test_ndcg_graded_relevance() -> None:
    ranked = ["a", "b"]
    grades = {"a": 3, "b": 1}
    assert ndcg_at_k(ranked, grades, 2) == 1.0
    assert ndcg_at_k(["b", "a"], grades, 2) < 1.0
    assert ndcg_at_k([], grades, 2) == 0.0


def test_no_relevant_returns_zero() -> None:
    assert recall_at_k(["a"], set(), 1) == 0.0
    assert mrr(["a"], set()) == 0.0
