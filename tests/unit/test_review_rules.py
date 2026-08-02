"""Initial review status rules."""

from __future__ import annotations

from aes_knowledge.review import (
    AUTO_ACCEPT_RULE_ID,
    initial_review_status,
)
from aes_knowledge.model import ReviewStatus


def test_deterministic_high_confidence_auto_accepts() -> None:
    status, reason, rule = initial_review_status(
        generation_method="DETERMINISTIC", confidence=0.8, source_count=1
    )
    assert status is ReviewStatus.ACCEPTED
    assert rule == AUTO_ACCEPT_RULE_ID


def test_deterministic_low_confidence_requires_review() -> None:
    status, reason, _rule = initial_review_status(
        generation_method="DETERMINISTIC", confidence=0.3, source_count=1
    )
    assert status is ReviewStatus.REVIEW_REQUIRED


def test_model_assisted_never_auto_accepts() -> None:
    status, reason, _rule = initial_review_status(
        generation_method="MODEL_ASSISTED", confidence=0.99, source_count=1
    )
    assert status is ReviewStatus.REVIEW_REQUIRED


def test_missing_source_is_rejected() -> None:
    status, reason, _rule = initial_review_status(
        generation_method="DETERMINISTIC", confidence=0.99, source_count=0
    )
    assert status is ReviewStatus.REJECTED


def test_conflict_and_near_duplicate_require_review() -> None:
    status, _reason, _rule = initial_review_status(
        generation_method="DETERMINISTIC", confidence=0.9, source_count=1, has_conflict=True
    )
    assert status is ReviewStatus.REVIEW_REQUIRED
    status2, _reason2, _rule2 = initial_review_status(
        generation_method="DETERMINISTIC", confidence=0.9, source_count=1, is_near_duplicate=True
    )
    assert status2 is ReviewStatus.REVIEW_REQUIRED
