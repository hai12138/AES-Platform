"""S7 acceptance: index -> hybrid search -> evaluation -> gates."""

from __future__ import annotations

from pathlib import Path

from aes_knowledge.retrieval.context import ContextAssembler
from aes_knowledge.retrieval.evaluation.runner import EvaluationRunner
from aes_knowledge.retrieval.model.types import SearchResult
from aes_knowledge.retrieval.retrieval import SearchOptions
from tests.fixtures.retrieval_helpers import (
    build_retrieval_harness,
    load_and_patch_dataset,
)


DATASET_PATH = Path(__file__).resolve().parents[1] / "fixtures" / "retrieval_dataset.yaml"


def test_s7_end_to_end_acceptance(tmp_path: Path) -> None:
    harness = build_retrieval_harness(tmp_path)
    indexer = harness["indexer"]
    repository = harness["retrieval_repository"]
    service = harness["retrieval"]

    # 1) Build the index; snapshot is READY, validated, deterministic.
    first = indexer.build(harness["projectors"])
    second = indexer.build(harness["projectors"])
    assert first["snapshot_id"] == second["snapshot_id"]
    assert indexer.index_validate(first["snapshot_id"])["valid"] is True
    assert repository.active_snapshot_id() == first["snapshot_id"]

    # 2) Exact rule lookup: authority-aware, exact first, valid citation.
    exact = service.search(
        "AES-500-001", options=SearchOptions(top_k=5, mode="hybrid")
    )
    assert exact["results"][0]["entity_id"] == "AES-500-001"
    assert exact["results"][0]["group"] == "exact"
    assert exact["results"][0]["citation"]["valid"] is True

    # 3) Chinese semantic query retrieves the rule and a valid citation.
    chinese = service.search(
        "外部工具调用必须设置超时", options=SearchOptions(top_k=5, mode="hybrid")
    )
    assert any(r["entity_id"] == "AES-500-001" for r in chinese["results"])

    # 4) Status/authority filtering is deterministic.
    default = service.search(
        "循环 终止", options=SearchOptions(top_k=10, mode="hybrid")
    )
    assert not any(r["entity_id"] == "CAND-9001" for r in default["results"])
    research = service.search(
        "循环 终止",
        options=SearchOptions(top_k=10, mode="hybrid", include_candidates=True),
    )
    assert any(r["entity_id"] == "CAND-9001" for r in research["results"])

    # 5) Context assembly is budgeted and ordered.
    package = ContextAssembler().assemble(
        [SearchResult.from_dict(item) for item in chinese["results"]],
        task="review",
        budget_tokens=2000,
    )
    assert package.used_tokens <= 2000
    assert package.sections[0]["section"] == "formal_rules"

    # 6) Evaluation across all five baselines; quality gates hold.
    dataset = load_and_patch_dataset(DATASET_PATH, repository)
    runner = EvaluationRunner(repository, service)
    result = runner.run(
        dataset,
        configs=[
            "exact-only",
            "bm25-only",
            "dense-only",
            "hybrid",
            "hybrid-rerank",
        ],
        top_k=10,
    )
    metrics = result["configs"]
    hybrid = metrics["hybrid"]
    assert metrics["exact-only"]["exact_lookup_accuracy"] == 1.0
    assert hybrid["forbidden_leakage"] == 0
    assert hybrid["filter_accuracy"] == 1.0
    assert hybrid["citation_accuracy"] == 1.0
    assert hybrid["recall_at_k"] >= metrics["bm25-only"]["recall_at_k"]
    assert hybrid["ndcg_at_k"] >= max(
        metrics["bm25-only"]["ndcg_at_k"], metrics["dense-only"]["ndcg_at_k"]
    )

    # 7) Eval run, comparison and report are persisted and reproducible.
    second_run = runner.run(
        dataset,
        configs=["exact-only", "bm25-only", "dense-only", "hybrid", "hybrid-rerank"],
        top_k=10,
    )
    assert second_run["reused"] is True
    assert second_run["configs"]["hybrid"]["recall_at_k"] == hybrid["recall_at_k"]
    assert runner.report(result["eval_run_id"])["status"] == "COMPLETED"

    # 8) Search runs and citations are immutable records.
    run = repository.get_search_run(exact["run_id"])
    assert run is not None and run["status"] == "COMPLETED"
    assert repository.citations_for_run(exact["run_id"])

    # 9) Rollback keeps the previous READY snapshot available.
    _insert_rule(harness)
    third = indexer.build(harness["projectors"])
    assert third["snapshot_id"] != first["snapshot_id"]
    activated = indexer.activate(first["snapshot_id"])
    assert activated["activated"] is True
    rolled = indexer.rollback()
    assert rolled["snapshot_id"] == third["snapshot_id"]

    harness["handle"].close()


def _insert_rule(harness) -> None:
    from datetime import datetime

    from aes_standards.storage.models import StandardRuleModel

    now = datetime.now().astimezone().replace(tzinfo=None)
    with harness["handle"].session() as session:
        session.add(
            StandardRuleModel(
                id="AES-1000-001",
                rule_id="AES-1000-001",
                current_version="1.0.0",
                title="部署必须使用版本锁定",
                description="部署必须使用版本锁定。",
                level="MUST",
                status="STABLE",
                domain="AES-1000",
                category="deployment",
                requirement="部署必须使用版本锁定。",
                rationale="保证可回滚。",
                risk="不可回滚部署。",
                remediation="锁定版本。",
                verification="{}",
                evidence_level="E3",
                provenance="{}",
                content_hash="rule-deploy-lock-001",
                reviewed_at=now,
                created_at=now,
                updated_at=now,
            )
        )
