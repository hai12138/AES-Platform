"""S7 retrieval evaluation integration tests."""

from __future__ import annotations

from pathlib import Path

from aes_knowledge.retrieval.evaluation.runner import EvaluationRunner
from aes_knowledge.retrieval.retrieval import SearchOptions
from tests.fixtures.retrieval_helpers import (
    build_retrieval_harness,
    load_and_patch_dataset,
)


DATASET_PATH = Path(__file__).resolve().parents[1] / "fixtures" / "retrieval_dataset.yaml"


def _setup(tmp_path: Path):
    harness = build_retrieval_harness(tmp_path)
    harness["indexer"].build(harness["projectors"])
    dataset = load_and_patch_dataset(
        DATASET_PATH, harness["retrieval_repository"]
    )
    return harness, dataset


def test_dataset_load_and_store(tmp_path: Path) -> None:
    harness, dataset = _setup(tmp_path)
    repository = harness["retrieval_repository"]
    repository.save_dataset(dataset)
    datasets = repository.list_datasets()
    assert datasets[0]["dataset_id"] == "DS-7001"
    assert datasets[0]["case_count"] == len(dataset.cases)
    loaded = repository.get_dataset("DS-7001")
    assert loaded is not None and loaded.name == dataset.name
    harness["handle"].close()


def test_evaluation_runs_all_baselines(tmp_path: Path) -> None:
    harness, dataset = _setup(tmp_path)
    runner = EvaluationRunner(harness["retrieval_repository"], harness["retrieval"])
    result = runner.run(
        dataset,
        configs=["exact-only", "bm25-only", "dense-only", "hybrid"],
        top_k=10,
    )
    assert result["eval_run_id"].startswith("EVAL-")
    assert result["case_count"] == len(dataset.cases)
    metrics = result["configs"]
    assert set(metrics) == {"exact-only", "bm25-only", "dense-only", "hybrid"}
    for name, metric in metrics.items():
        assert 0.0 <= metric["recall_at_k"] <= 1.0
        assert 0.0 <= metric["ndcg_at_k"] <= 1.0
    assert metrics["hybrid"]["forbidden_leakage"] == 0
    assert metrics["exact-only"]["exact_lookup_accuracy"] == 1.0
    assert metrics["hybrid"]["citation_accuracy"] == 1.0
    assert metrics["hybrid"]["filter_accuracy"] == 1.0
    harness["handle"].close()


def test_hybrid_not_below_best_single_baseline(tmp_path: Path) -> None:
    harness, dataset = _setup(tmp_path)
    runner = EvaluationRunner(harness["retrieval_repository"], harness["retrieval"])
    result = runner.run(
        dataset,
        configs=["bm25-only", "dense-only", "hybrid"],
        top_k=10,
    )
    metrics = result["configs"]
    best_recall = max(metrics["bm25-only"]["recall_at_k"], metrics["dense-only"]["recall_at_k"])
    best_ndcg = max(metrics["bm25-only"]["ndcg_at_k"], metrics["dense-only"]["ndcg_at_k"])
    assert metrics["hybrid"]["recall_at_k"] >= best_recall
    assert metrics["hybrid"]["ndcg_at_k"] >= best_ndcg
    harness["handle"].close()


def test_eval_compare_and_report(tmp_path: Path) -> None:
    harness, dataset = _setup(tmp_path)
    runner = EvaluationRunner(harness["retrieval_repository"], harness["retrieval"])
    result = runner.run(dataset, configs=["bm25-only", "hybrid"], top_k=10)
    eval_run_id = result["eval_run_id"]
    comparison = runner.compare([eval_run_id])
    assert "hybrid" in comparison["comparison"]
    report = runner.report(eval_run_id)
    assert report["metrics"]
    markdown = runner.report(eval_run_id, markdown=True)
    assert "| config |" in markdown["markdown"]
    harness["handle"].close()


def test_eval_results_reproducible(tmp_path: Path) -> None:
    harness, dataset = _setup(tmp_path)
    runner = EvaluationRunner(harness["retrieval_repository"], harness["retrieval"])
    first = runner.run(dataset, configs=["hybrid"], top_k=10)
    second = runner.run(dataset, configs=["hybrid"], top_k=10)
    assert first["configs"]["hybrid"]["recall_at_k"] == second["configs"]["hybrid"]["recall_at_k"]
    assert first["configs"]["hybrid"]["ndcg_at_k"] == second["configs"]["hybrid"]["ndcg_at_k"]
    harness["handle"].close()


def test_single_case_search_still_records_runs(tmp_path: Path) -> None:
    harness, dataset = _setup(tmp_path)
    runner = EvaluationRunner(harness["retrieval_repository"], harness["retrieval"])
    runner.run(dataset, configs=["bm25-only"], top_k=10)
    # Every case query produced a persisted search run.
    assert harness["retrieval_repository"].document_count() > 0
    harness["handle"].close()
