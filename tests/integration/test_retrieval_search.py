"""S7 hybrid search pipeline integration tests."""

from __future__ import annotations

from pathlib import Path

from aes_knowledge.retrieval.retrieval import SearchOptions
from tests.fixtures.retrieval_helpers import build_retrieval_harness


def _harness(tmp_path: Path):
    harness = build_retrieval_harness(tmp_path)
    harness["indexer"].build(harness["projectors"])
    return harness


def test_exact_rule_id_search_returns_rule_first(tmp_path: Path) -> None:
    harness = _harness(tmp_path)
    response = harness["retrieval"].search(
        "AES-500-001",
        options=SearchOptions(top_k=5, mode="hybrid"),
    )
    results = response["results"]
    assert results
    assert results[0]["group"] == "exact"
    assert results[0]["entity_id"] == "AES-500-001"
    assert results[0]["authority_level"] == "L7"
    assert results[0]["citation"]["valid"] is True
    assert response["index_snapshot_id"]
    harness["handle"].close()


def test_chinese_concept_search_returns_rule(tmp_path: Path) -> None:
    harness = _harness(tmp_path)
    response = harness["retrieval"].search(
        "外部工具调用必须设置超时",
        options=SearchOptions(top_k=5, mode="hybrid"),
    )
    entity_ids = [result["entity_id"] for result in response["results"]]
    assert "AES-500-001" in entity_ids
    harness["handle"].close()


def test_english_query_via_keywords(tmp_path: Path) -> None:
    harness = _harness(tmp_path)
    response = harness["retrieval"].search(
        "external tool calls must define a timeout",
        options=SearchOptions(top_k=5, mode="hybrid"),
    )
    entity_ids = [result["entity_id"] for result in response["results"]]
    assert "AES-500-001" in entity_ids
    harness["handle"].close()


def test_default_hides_review_required_candidate(tmp_path: Path) -> None:
    harness = _harness(tmp_path)
    default = harness["retrieval"].search(
        "循环 终止",
        options=SearchOptions(top_k=10, mode="hybrid"),
    )
    assert not any(
        result["entity_id"] == "CAND-9001" for result in default["results"]
    )
    research = harness["retrieval"].search(
        "循环 终止",
        options=SearchOptions(top_k=10, mode="hybrid", include_candidates=True),
    )
    assert any(
        result["entity_id"] == "CAND-9001" for result in research["results"]
    )
    harness["handle"].close()


def test_deprecated_rule_requires_flag(tmp_path: Path) -> None:
    harness = _harness(tmp_path)
    default = harness["retrieval"].search(
        "旧版日志格式",
        options=SearchOptions(top_k=10, mode="hybrid"),
    )
    assert not any(
        result["entity_id"] == "AES-900-001" for result in default["results"]
    )
    included = harness["retrieval"].search(
        "旧版日志格式",
        options=SearchOptions(top_k=10, mode="hybrid", include_deprecated=True),
    )
    assert any(
        result["entity_id"] == "AES-900-001" for result in included["results"]
    )
    harness["handle"].close()


def test_profile_search_returns_profile(tmp_path: Path) -> None:
    harness = _harness(tmp_path)
    response = harness["retrieval"].search(
        "coding-agent profile",
        options=SearchOptions(top_k=5, mode="hybrid"),
    )
    assert any(
        result["entity_id"] == "coding-agent" for result in response["results"]
    )
    harness["handle"].close()


def test_no_answer_returns_empty(tmp_path: Path) -> None:
    harness = _harness(tmp_path)
    response = harness["retrieval"].search(
        "量子隧穿与煎蛋烹饪的相似性",
        options=SearchOptions(top_k=10, mode="hybrid"),
    )
    assert response["results"] == []
    harness["handle"].close()


def test_authority_not_mixed_with_relevance(tmp_path: Path) -> None:
    harness = _harness(tmp_path)
    response = harness["retrieval"].search(
        "外部工具调用必须设置超时",
        options=SearchOptions(top_k=10, mode="hybrid"),
    )
    assert any(
        result["entity_id"] == "AES-500-001" for result in response["results"][:5]
    )
    for result in response["results"]:
        assert "relevance_score" in result
        assert "authority_level" in result
    harness["handle"].close()


def test_bm25_only_and_dense_only_and_hybrid_modes(tmp_path: Path) -> None:
    harness = _harness(tmp_path)
    query = "外部工具调用必须设置超时"
    bm25 = harness["retrieval"].search(
        query, options=SearchOptions(top_k=5, mode="bm25-only")
    )
    dense = harness["retrieval"].search(
        query, options=SearchOptions(top_k=5, mode="dense-only")
    )
    hybrid = harness["retrieval"].search(
        query, options=SearchOptions(top_k=5, mode="hybrid")
    )
    assert all(result["source"] == "sparse" for result in bm25["results"])
    assert all(result["source"] == "dense" for result in dense["results"])
    assert any(result["source"] == "fusion" for result in hybrid["results"])
    harness["handle"].close()


def test_search_run_and_citations_persisted(tmp_path: Path) -> None:
    harness = _harness(tmp_path)
    response = harness["retrieval"].search(
        "AES-500-001",
        options=SearchOptions(top_k=3, mode="hybrid"),
    )
    run_id = response["run_id"]
    assert run_id
    run = harness["retrieval_repository"].get_search_run(run_id)
    assert run is not None
    assert run["status"] == "COMPLETED"
    assert run["query_type"] == "EXACT_ID_LOOKUP"
    citations = harness["retrieval_repository"].citations_for_run(run_id)
    assert citations
    assert any(citation["valid"] for citation in citations)
    harness["handle"].close()


def test_context_assembly_returns_structured_package(tmp_path: Path) -> None:
    harness = _harness(tmp_path)
    from aes_knowledge.retrieval.context import ContextAssembler
    from aes_knowledge.retrieval.model.types import SearchResult

    response = harness["retrieval"].search(
        "外部工具调用必须设置超时",
        options=SearchOptions(top_k=5, mode="hybrid"),
    )
    results = [SearchResult.from_dict(item) for item in response["results"]]
    package = ContextAssembler().assemble(
        results, task="审查工具超时配置", budget_tokens=2000
    )
    assert package.used_tokens <= 2000
    assert package.sections
    section_names = [section["section"] for section in package.sections]
    assert section_names[0] == "formal_rules"
    harness["handle"].close()
