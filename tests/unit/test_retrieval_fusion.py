"""S7 RRF fusion tests."""

from __future__ import annotations

from aes_knowledge.retrieval.fusion import fusion_rank_sources, rrf


def test_rrf_prefers_high_ranks_across_lists() -> None:
    fused = rrf(
        [
            [("a", 1.0), ("b", 0.5)],
            [("b", 1.0), ("a", 0.9), ("c", 0.1)],
        ]
    )
    ids = [item[0] for item in fused]
    assert set(ids[:2]) == {"a", "b"}
    scores = {item[0]: item[1] for item in fused}
    assert scores["a"] == scores["b"] > scores["c"]


def test_rrf_is_deterministic() -> None:
    lists = [[("x", 1.0), ("y", 0.5)], [("y", 1.0)]]
    assert rrf(lists) == rrf(lists)


def test_rrf_records_source_ranks() -> None:
    fused = rrf([[("a", 1.0)], [("a", 1.0)]])
    _doc_id, _score, ranks = fused[0]
    assert ranks == {"list_0": 1, "list_1": 1}


def test_fusion_rank_sources_maps_names() -> None:
    mapped = fusion_rank_sources(
        {"list_0": 3, "list_1": 7}, source_names=["sparse", "dense"]
    )
    assert mapped == {"sparse": 3, "dense": 7}
