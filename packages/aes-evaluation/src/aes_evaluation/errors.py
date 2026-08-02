"""Typed errors for the S9 evaluation subsystem."""

from __future__ import annotations

from aes_core.errors.base import AesError
from aes_core.errors.codes import ErrorCode


class EvaluationError(AesError):
    pass


class ApprovalRequiredError(EvaluationError):
    pass


class EnvironmentBlockedError(EvaluationError):
    pass


class DatasetValidationError(EvaluationError):
    pass


def approval_required(message: str) -> ApprovalRequiredError:
    return ApprovalRequiredError(ErrorCode.OP_NOT_ALLOWED, message)


def environment_blocked(message: str) -> EnvironmentBlockedError:
    return EnvironmentBlockedError(ErrorCode.OP_NOT_ALLOWED, message)


def dataset_invalid(message: str) -> DatasetValidationError:
    return DatasetValidationError(ErrorCode.COMPILE_INVALID, message)
