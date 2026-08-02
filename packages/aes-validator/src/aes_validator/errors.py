"""Typed errors for the validator."""

from __future__ import annotations

from aes_core.errors.base import AesError
from aes_core.errors.codes import ErrorCode


class ValidatorError(AesError):
    pass


class ResolutionError(ValidatorError):
    pass


def resolution_failure(message: str) -> ResolutionError:
    return ResolutionError(ErrorCode.SNAPSHOT_NOT_FOUND, message)
