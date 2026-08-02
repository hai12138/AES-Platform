"""Retrieval evaluation: datasets, metrics, baselines and reports."""

from aes_knowledge.retrieval.evaluation.dataset import load_dataset, validate_dataset_id
from aes_knowledge.retrieval.evaluation.metrics import (
    aggregate_metrics,
    evaluate_case,
)
from aes_knowledge.retrieval.evaluation.runner import EvaluationRunner

__all__ = [
    "load_dataset",
    "validate_dataset_id",
    "evaluate_case",
    "aggregate_metrics",
    "EvaluationRunner",
]
