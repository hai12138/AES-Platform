"""Project experience distillation (S12 §30)."""

from __future__ import annotations

import hashlib
import uuid
from typing import Any

from aes_migration.model import ExperienceCandidate
from aes_migration.storage.repository import MigrationRepository


def _new_id(prefix: str) -> str:
    return f"{prefix}-" + uuid.uuid4().hex[:12].upper()


class ExperienceDistillationService:
    """Generate experience candidates from migration evidence; never promotes directly."""

    def __init__(self, repository: MigrationRepository, *, enqueue_review: Any = None) -> None:
        self.repository = repository
        self.enqueue_review = enqueue_review  # optional knowledge review callback

    def distill(
        self,
        *,
        project_id: str,
        baseline: dict[str, Any],
        change_sets: list[dict[str, Any]],
        stage_results: list[dict[str, Any]],
        comparisons: list[dict[str, Any]],
        failures: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        candidates: list[ExperienceCandidate] = []
        baseline_must = baseline.get("audit", {}).get("must_fail", [])
        resolved = len(baseline_must) > 0 and all(
            result.get("status") == "PASSED" for result in stage_results
        )
        if resolved and baseline_must:
            title = "Migration resolved baseline MUST findings"
            description = (
                "A project migration resolved MUST-level static findings through staged, "
                "approved changes with per-stage gates. Single-project evidence; not E4."
            )
            dedup_key = hashlib.sha256(
                f"{project_id}|{title}".encode("utf-8")
            ).hexdigest()[:16]
            candidates.append(
                ExperienceCandidate(
                    candidate_id=_new_id("EXP"),
                    project_id=project_id,
                    title=title,
                    description=description,
                    evidence_level="E3",
                    source_refs=[
                        baseline["baseline_id"],
                        *(comparison.get("comparison_id", "") for comparison in comparisons[:1]),
                    ],
                    scope_limits="Fixture projects; requires reproduction before promotion",
                    dedup_key=dedup_key,
                )
            )
        for failure in failures or []:
            title = f"Migration failure pattern: {failure.get('pattern', 'unknown')}"
            candidates.append(
                ExperienceCandidate(
                    candidate_id=_new_id("EXP"),
                    project_id=project_id,
                    title=title,
                    description=failure.get("description", ""),
                    evidence_level="E3",
                    source_refs=[failure.get("rollback_id", "")],
                    scope_limits="Negative evidence; kept for reproducibility",
                    dedup_key=hashlib.sha256(f"{project_id}|{title}".encode("utf-8")).hexdigest()[:16],
                )
            )
        persisted: list[dict[str, Any]] = []
        for candidate in candidates:
            payload = candidate.to_dict()
            self.repository.save_experience_candidate(payload)
            if self.enqueue_review is not None:
                try:
                    self.enqueue_review(
                        atom_id=candidate.candidate_id,
                        reason="experience distillation review queue",
                    )
                except Exception:
                    pass
            persisted.append(payload)
        return {"project_id": project_id, "candidates": persisted, "count": len(persisted)}

    def candidates(self, project_id: str = "") -> list[dict[str, Any]]:
        return self.repository.list_experience_candidates(project_id)
