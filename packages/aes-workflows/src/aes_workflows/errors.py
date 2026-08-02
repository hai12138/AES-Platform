"""Typed errors for the workflow engine."""

from __future__ import annotations

from aes_core.errors.base import AesError
from aes_core.errors.codes import ErrorCode


class WorkflowError(AesError):
    pass


class WorkflowValidationError(WorkflowError):
    pass


def workflow_invalid(message: str) -> WorkflowValidationError:
    return WorkflowValidationError(ErrorCode.COMPILE_INVALID, message)
