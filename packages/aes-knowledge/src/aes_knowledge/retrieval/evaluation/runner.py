"""Evaluation runner: baseline comparison over a retrieval dataset."""

from __future__ import annotations

import time
from pathlib import Path
from typing import Any

from aes_knowledge.retrieval.evaluation.dataset import load_dataset
from aes_knowledge.retrieval.evaluation.metrics import (
    aggregate_metrics,
    evaluate_case,
)
from aes_knowledge.retrieval.model.enums import RetrievalConfigName
from aes_knowledge.retrieval.model.types import (
    RetrievalCase,
    RetrievalDataset,
    RetrievalMetrics,
)
from aes_knowledge.retrieval.retrieval import RetrievalService, SearchOptions
from aes_knowledge.retrieval.storage.repository import RetrievalRepository
from aes_knowledge.retrieval.util import stable_hash
from aes_knowledge.retrieval.version import RETRIEVAL_VERSION


CONFIG_MODES: dict[str, str] = {
    RetrievalConfigName.EXACT_ONLY.value: "exact-only",
    RetrievalConfigName.BM25_ONLY.value: "bm25-only",
    RetrievalConfigName.DENSE_ONLY.value: "dense-only",
    RetrievalConfigName.HYBRID.value: "hybrid",
    RetrievalConfigName.HYBRID_RERANK.value: "hybrid-rerank",
    "hybrid": "hybrid",
    "hybrid-rerank": "hybrid-rerank",
}


class EvaluationRunner:
    def __init__(
        self,
        repository: RetrievalRepository,
        retrieval: RetrievalService,
    ) -> None:
        self.repository = repository
        self.retrieval = retrieval

    def run(
        self,
        dataset: RetrievalDataset | None = None,
        *,
        dataset_path: str | None = None,
        configs: list[str] | None = None,
        top_k: int = 10,
        snapshot_id: str | None = None,
    ) -> dict[str, Any]:
        if dataset is None:
            if dataset_path is None:
                raise ValueError("dataset or dataset_path is required")
            dataset = load_dataset(Path(dataset_path))
        self.repository.save_dataset(dataset)
        selected = configs or list(CONFIG_MODES)
        unknown = [name for name in selected if name not in CONFIG_MODES]
        if unknown:
            raise ValueError(f"unknown retrieval configs: {unknown}")
        dataset = self._resolve_entity_refs(dataset)
        active = (
            snapshot_id
            or self.repository.active_snapshot_id()
            or self.repository.latest_ready_snapshot()["snapshot_id"]
        )
        eval_run_id = (
            "EVAL-"
            + stable_hash(
                dataset.dataset_id,
                dataset.version,
                str(top_k),
                ",".join(selected),
                active,
                length=16,
            ).upper()
        )
        existing_run = self.repository.get_eval_run(eval_run_id)
        if existing_run is not None and existing_run["status"] == "COMPLETED":
            return {
                "eval_run_id": eval_run_id,
                "dataset_id": dataset.dataset_id,
                "dataset_version": dataset.version,
                "snapshot_id": existing_run["snapshot_id"],
                "top_k": existing_run["top_k"],
                "configs": self.repository.get_metrics(eval_run_id),
                "case_count": len(dataset.cases),
                "retrieval_version": RETRIEVAL_VERSION,
                "reused": True,
            }
        self.repository.create_eval_run(eval_run_id, dataset.dataset_id, active, top_k)
        diagnostics: list[dict[str, Any]] = []
        per_config: dict[str, RetrievalMetrics] = {}
        for config_name in selected:
            metrics, case_issues = self._run_config(
                dataset, config_name, active, top_k
            )
            per_config[config_name] = metrics
            for issue in case_issues:
                self.repository.add_diagnostic(
                    eval_run_id,
                    case_id=issue["case_id"],
                    config_name=config_name,
                    level=issue["level"],
                    message=issue["message"],
                )
            diagnostics.extend(case_issues)
        for config_name, metrics in per_config.items():
            self.repository.save_metrics(eval_run_id, metrics)
        self.repository.finish_eval_run(eval_run_id)
        return {
            "eval_run_id": eval_run_id,
            "dataset_id": dataset.dataset_id,
            "dataset_version": dataset.version,
            "snapshot_id": active,
            "top_k": top_k,
            "configs": {
                name: metrics.to_dict() for name, metrics in per_config.items()
            },
            "case_count": len(dataset.cases),
            "retrieval_version": RETRIEVAL_VERSION,
        }

    def compare(self, eval_run_ids: list[str]) -> dict[str, Any]:
        rows: dict[str, dict[str, Any]] = {}
        for eval_run_id in eval_run_ids:
            metrics = self.repository.get_metrics(eval_run_id)
            for config_name, payload in metrics.items():
                row = rows.setdefault(config_name, {})
                row[eval_run_id] = payload
        return {
            "eval_run_ids": eval_run_ids,
            "comparison": rows,
        }

    def report(self, eval_run_id: str, *, markdown: bool = False) -> dict[str, Any]:
        run = self.repository.get_eval_run(eval_run_id)
        if run is None:
            raise ValueError(f"unknown eval run {eval_run_id}")
        metrics = self.repository.get_metrics(eval_run_id)
        data = {
            "eval_run_id": eval_run_id,
            "dataset_id": run["dataset_id"],
            "snapshot_id": run["snapshot_id"],
            "top_k": run["top_k"],
            "status": run["status"],
            "metrics": metrics,
        }
        if markdown:
            lines = [
                f"# Retrieval Evaluation {eval_run_id}",
                "",
                f"- dataset: {run['dataset_id']}",
                f"- snapshot: {run['snapshot_id']}",
                f"- top_k: {run['top_k']}",
                "",
                "| config | Recall@K | MRR | nDCG@K | CitationAcc | Forbidden | P95ms |",
                "| --- | --- | --- | --- | --- | --- | --- |",
            ]
            for config_name, payload in sorted(metrics.items()):
                lines.append(
                    f"| {config_name} | {payload.get('recall_at_k', 0):.3f} | "
                    f"{payload.get('mrr', 0):.3f} | {payload.get('ndcg_at_k', 0):.3f} | "
                    f"{payload.get('citation_accuracy', 0):.3f} | "
                    f"{payload.get('forbidden_leakage', 0)} | "
                    f"{payload.get('p95_latency_ms', 0):.1f} |"
                )
            data["markdown"] = "\n".join(lines)
        return data

    def _run_config(
        self,
        dataset: RetrievalDataset,
        config_name: str,
        snapshot_id: str,
        top_k: int,
    ) -> tuple[RetrievalMetrics, list[dict[str, Any]]]:
        mode = CONFIG_MODES[config_name]
        per_case: list[dict[str, float]] = []
        issues: list[dict[str, Any]] = []
        for case in dataset.cases:
            started = time.perf_counter()
            response = self.retrieval.search(
                case.query,
                options=SearchOptions(
                    top_k=top_k,
                    snapshot_id=snapshot_id,
                    mode=mode,
                    use_reranker=(mode == "hybrid-rerank"),
                    include_candidates=bool(case.filters.get("include_candidates", False)),
                    include_deprecated=bool(case.filters.get("include_deprecated", False)),
                    document_types=case.filters.get("document_types", []) or [],
                    statuses=case.filters.get("statuses", []) or [],
                ),
            )
            latency_ms = (time.perf_counter() - started) * 1000
            ranked_ids = [result["document_id"] for result in response["results"]]
            case_metrics = evaluate_case(
                case,
                ranked_ids,
                top_k=top_k,
                result_docs=response["results"],
                latency_ms=latency_ms,
            )
            per_case.append(case_metrics)
            if case_metrics["forbidden_leakage"] > 0:
                issues.append(
                    {
                        "case_id": case.case_id,
                        "level": "ERROR",
                        "message": "forbidden document leaked into results",
                    }
                )
            if case_metrics["citation_accuracy"] < 1.0:
                issues.append(
                    {
                        "case_id": case.case_id,
                        "level": "WARN",
                        "message": "citation accuracy below 1.0",
                    }
                )
        metrics = aggregate_metrics(
            config_name=config_name,
            dataset_id=dataset.dataset_id,
            snapshot_id=snapshot_id,
            top_k=top_k,
            per_case=per_case,
        )
        return metrics, issues

    def _resolve_entity_refs(
        self, dataset: RetrievalDataset
    ) -> RetrievalDataset:
        """Resolve ``entity:`` references in cases to concrete document ids."""
        by_type_and_entity: dict[tuple[str, str], list[str]] = {}
        by_entity: dict[str, list[str]] = {}
        for doc in self.repository.list_documents():
            entity_id = str(doc.get("entity_id", ""))
            doc_type = str(doc.get("document_type", ""))
            by_type_and_entity.setdefault((doc_type, entity_id), []).append(
                doc["document_id"]
            )
            by_entity.setdefault(entity_id, []).append(
                doc["document_id"]
            )

        def resolve(ref: str) -> str:
            if ref.startswith("entity:"):
                rest = ref[len("entity:") :]
                parts = rest.split(":", 1)
                candidates = by_entity.get(rest, [])
                if not candidates and len(parts) == 2:
                    doc_type, entity_id = parts
                    candidates = by_type_and_entity.get((doc_type, entity_id), [])
                return candidates[-1] if candidates else ref
            return ref

        resolved_cases = []
        for case in dataset.cases:
            resolved_cases.append(
                RetrievalCase(
                    case_id=case.case_id,
                    query=case.query,
                    query_type=case.query_type,
                    language=case.language,
                    filters=case.filters,
                    expected_exact_ids=[resolve(ref) for ref in case.expected_exact_ids],
                    relevant_documents=[resolve(ref) for ref in case.relevant_documents],
                    relevance_grades={
                        resolve(ref): grade for ref, grade in case.relevance_grades.items()
                    },
                    forbidden_documents=[resolve(ref) for ref in case.forbidden_documents],
                    expected_authority=case.expected_authority,
                    expected_citations=case.expected_citations,
                    notes=case.notes,
                    source=case.source,
                )
            )
        return RetrievalDataset(
            dataset_id=dataset.dataset_id,
            name=dataset.name,
            version=dataset.version,
            description=dataset.description,
            cases=resolved_cases,
        )


__all__ = ["EvaluationRunner", "CONFIG_MODES"]
