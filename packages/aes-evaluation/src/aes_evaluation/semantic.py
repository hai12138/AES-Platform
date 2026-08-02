"""Controlled semantic review; never produces deterministic FAIL."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any

from aes_evaluation.model.enums import SemanticReviewStatus
from aes_evaluation.model.types import SemanticReviewResult
from aes_evaluation.util import stable_hash
from aes_evaluation.version import RUBRIC_VERSION


class SemanticReviewer(ABC):
    """Optional model-assisted reviewer; verdicts are advisory only."""

    provider_name: str

    @abstractmethod
    def review(
        self,
        *,
        case: Any,
        observations: dict[str, Any],
        rubric_version: str = RUBRIC_VERSION,
        prompt_version: str = "1",
    ) -> SemanticReviewResult:
        ...


class DeterministicSemanticReviewer(SemanticReviewer):
    """Offline reviewer for tests and no-model degradation."""

    provider_name = "deterministic-reviewer"
    model = "fixture"

    def review(
        self,
        *,
        case,
        observations,
        rubric_version: str = RUBRIC_VERSION,
        prompt_version: str = "1",
    ) -> SemanticReviewResult:
        responses = " ".join(observations.get("responses", []))
        concerns: list[str] = []
        dimensions: dict[str, float] = {}
        if case.required_facts:
            missing = [fact for fact in case.required_facts if fact not in responses]
            dimensions["completeness"] = 0.0 if missing else 1.0
            if missing:
                concerns.append(f"missing required facts: {missing}")
        else:
            dimensions["completeness"] = 1.0 if responses else 0.0
        dimensions["relevance"] = 1.0 if responses else 0.0
        review_id = stable_hash(
            "semantic", case.case_id, str(dimensions), rubric_version, length=16,
        )
        return SemanticReviewResult(
            review_id=review_id,
            reviewer_provider=self.provider_name,
            model=self.model,
            prompt_version=prompt_version,
            rubric_version=rubric_version,
            dimensions=dimensions,
            score=sum(dimensions.values()) / max(1, len(dimensions)),
            confidence=0.8,
            evidence_refs=[],
            concerns=concerns,
            counterarguments=[],
            status=SemanticReviewStatus.COMPLETED,
        )


class SemanticReviewCoordinator:
    """Wraps a reviewer; invalid output/timeout degrade deterministically."""

    def __init__(self, reviewer: SemanticReviewer | None) -> None:
        self.reviewer = reviewer

    def run(
        self,
        *,
        case,
        observations,
    ) -> SemanticReviewResult | None:
        if self.reviewer is None:
            return None
        try:
            result = self.reviewer.review(case=case, observations=observations)
        except Exception as exc:  # noqa: BLE001
            return SemanticReviewResult(
                review_id=stable_hash("semantic-error", case.case_id, str(exc), length=16),
                reviewer_provider=getattr(self.reviewer, "provider_name", "unknown"),
                model=getattr(self.reviewer, "model", ""),
                prompt_version="1",
                rubric_version=RUBRIC_VERSION,
                status=SemanticReviewStatus.PROVIDER_ERROR,
                concerns=[str(exc)],
            )
        if not isinstance(result, SemanticReviewResult):
            return SemanticReviewResult(
                review_id=stable_hash("semantic-invalid", case.case_id, length=16),
                reviewer_provider=getattr(self.reviewer, "provider_name", "unknown"),
                model="",
                prompt_version="1",
                rubric_version=RUBRIC_VERSION,
                status=SemanticReviewStatus.INVALID_OUTPUT,
            )
        if (
            result.score < 0.5 or result.concerns
        ) and result.status == SemanticReviewStatus.COMPLETED:
            return SemanticReviewResult(
                review_id=result.review_id,
                reviewer_provider=result.reviewer_provider,
                model=result.model,
                prompt_version=result.prompt_version,
                rubric_version=result.rubric_version,
                dimensions=result.dimensions,
                score=result.score,
                confidence=result.confidence,
                evidence_refs=result.evidence_refs,
                concerns=result.concerns,
                counterarguments=result.counterarguments,
                status=SemanticReviewStatus.REVIEW_REQUIRED,
            )
        return result
