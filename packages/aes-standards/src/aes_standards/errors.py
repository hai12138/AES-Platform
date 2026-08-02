"""Structured errors for the standards domain (S6)."""

from __future__ import annotations

from aes_core.errors import AesError, ErrorCode, ReviewRequiredError


class StandardsError(AesError):
    pass


class CandidateNotFoundError(StandardsError):
    def __init__(self, candidate_id: str) -> None:
        super().__init__(
            ErrorCode.OP_NOT_ALLOWED,
            f"unknown rule candidate {candidate_id}",
            details={"candidate_id": candidate_id},
        )


class RuleNotFoundError(StandardsError):
    def __init__(self, rule_id: str) -> None:
        super().__init__(
            ErrorCode.OP_NOT_ALLOWED,
            f"unknown standard rule {rule_id}",
            details={"rule_id": rule_id},
        )


class ProfileNotFoundError(StandardsError):
    def __init__(self, profile_id: str) -> None:
        super().__init__(
            ErrorCode.OP_NOT_ALLOWED,
            f"unknown profile {profile_id}",
            details={"profile_id": profile_id},
        )


class GovernanceBlockedError(StandardsError):
    """Raised when a governance action violates evidence or lifecycle gates."""

    def __init__(self, message: str, *, details: dict | None = None) -> None:
        super().__init__(
            ErrorCode.OP_NOT_ALLOWED,
            message,
            details=details or {},
        )


class GovernanceReviewRequiredError(ReviewRequiredError):
    pass


class ReleaseBlockedError(StandardsError):
    def __init__(self, message: str, *, details: dict | None = None) -> None:
        super().__init__(
            ErrorCode.OP_NOT_ALLOWED,
            message,
            details=details or {},
        )
