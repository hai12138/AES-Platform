"""Typed errors for the skill compiler."""

from __future__ import annotations

from aes_core.errors.base import AesError
from aes_core.errors.codes import ErrorCode


class SkillError(AesError):
    pass


class SkillValidationError(SkillError):
    pass


def skill_invalid(message: str) -> SkillValidationError:
    return SkillValidationError(ErrorCode.COMPILE_INVALID, message)
