"""Unit tests for the unified error model."""

from __future__ import annotations

import pytest

from aes_core.errors import (
    AesError,
    ErrorCategory,
    ErrorCode,
    ReviewRequiredError,
    StorageVersionError,
)


def test_error_hierarchy_and_serialization() -> None:
    error = AesError(ErrorCode.CFG_PARSE, "bad config", details={"path": "x"})
    assert error.code is ErrorCode.CFG_PARSE
    assert error.category is ErrorCategory.CONFIG
    assert error.to_dict()["error_code"] == "cfg.parse"
    assert error.is_review_required is False


def test_review_required_is_distinct_from_deterministic_failure() -> None:
    review = ReviewRequiredError("needs human review", details={"rule": "AES-600-001"})
    assert review.code is ErrorCode.REVIEW_REQUIRED
    assert review.category is ErrorCategory.REVIEW
    assert review.is_review_required is True
    deterministic = AesError(ErrorCode.STORAGE_OPEN, "cannot open storage")
    assert deterministic.is_review_required is False


def test_storage_version_error_carries_versions() -> None:
    error = StorageVersionError("too new", actual=2, current=1, min_supported=1)
    assert error.actual == 2
    assert error.current == 1
    assert error.details["actual"] == 2
    assert error.code is ErrorCode.STORAGE_VERSION


def test_message_and_cause() -> None:
    cause = ValueError("boom")
    error = AesError(ErrorCode.INTERNAL, "wrapped", cause=cause)
    assert error.cause is cause
    assert error.message == "wrapped"


def test_unknown_code_defaults_to_internal() -> None:
    with pytest.raises(ValueError):
        AesError("not-a-code", "x")
