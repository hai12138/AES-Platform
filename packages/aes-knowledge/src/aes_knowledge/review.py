"""Review queue and lifecycle decisions."""

from __future__ import annotations

from aes_knowledge.model import ReviewStatus

AUTO_ACCEPT_RULE_ID = "deterministic-validation:v1"
MIN_AUTO_ACCEPT_CONFIDENCE = 0.6


def initial_review_status(
    *,
    generation_method: str,
    confidence: float,
    source_count: int,
    has_conflict: bool = False,
    is_near_duplicate: bool = False,
) -> tuple[ReviewStatus, str | None, str | None]:
    """Decide the initial review status and auto-accept rule id (if any).

    Rules:
    * missing sources -> REJECTED (never acceptable);
    * model-assisted -> REVIEW_REQUIRED (never auto-accepted);
    * conflict / near-duplicate -> REVIEW_REQUIRED;
    * deterministic with valid sources, confidence >= threshold and no
      conflict -> ACCEPTED via the auto rule (recorded).
    """
    if source_count < 1:
        return ReviewStatus.REJECTED, "missing source blocks", None
    if generation_method == "MODEL_ASSISTED":
        return ReviewStatus.REVIEW_REQUIRED, "model-assisted extraction requires human review", None
    if has_conflict:
        return ReviewStatus.REVIEW_REQUIRED, "conflicting knowledge detected", None
    if is_near_duplicate:
        return ReviewStatus.REVIEW_REQUIRED, "near duplicate requires human review", None
    if generation_method == "DETERMINISTIC" and confidence >= MIN_AUTO_ACCEPT_CONFIDENCE:
        return ReviewStatus.ACCEPTED, None, AUTO_ACCEPT_RULE_ID
    return ReviewStatus.REVIEW_REQUIRED, "low confidence deterministic candidate", None
