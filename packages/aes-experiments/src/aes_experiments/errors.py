"""Structured errors for the experiment domain (S5)."""

from __future__ import annotations

from aes_core.errors import AesError, ErrorCode


class ExperimentError(AesError):
    pass


class ExperimentNotFoundError(ExperimentError):
    def __init__(self, experiment_id: str) -> None:
        super().__init__(
            ErrorCode.OP_NOT_ALLOWED,
            f"unknown experiment {experiment_id}",
            details={"experiment_id": experiment_id},
        )


class ManifestInvalidError(ExperimentError):
    def __init__(self, message: str, *, details: dict | None = None) -> None:
        super().__init__(
            ErrorCode.CFG_INVALID,
            f"invalid experiment manifest: {message}",
            details=details or {},
        )


class ApprovalRequiredError(ExperimentError):
    def __init__(self, message: str, *, details: dict | None = None) -> None:
        super().__init__(
            ErrorCode.OP_NOT_ALLOWED,
            message,
            details=details or {},
        )


class RunnerSecurityError(ExperimentError):
    def __init__(
        self,
        message: str,
        *,
        details: dict | None = None,
        cause: BaseException | None = None,
    ) -> None:
        super().__init__(
            ErrorCode.PATH_TRAVERSAL,
            message,
            details=details or {},
            cause=cause,
        )


class RunImmutabilityError(ExperimentError):
    def __init__(self, message: str, run_id: str) -> None:
        super().__init__(
            ErrorCode.OP_NOT_ALLOWED,
            message,
            details={"run_id": run_id},
        )
