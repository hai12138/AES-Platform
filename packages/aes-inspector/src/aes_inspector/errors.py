"""Typed errors for the inspector."""

from __future__ import annotations

from aes_core.errors.base import AesError
from aes_core.errors.codes import ErrorCode


class InspectorError(AesError):
    pass


class ScanBoundaryError(InspectorError):
    pass


class ScanLimitError(InspectorError):
    pass


class DetectorError(InspectorError):
    pass


def scan_boundary(message: str) -> ScanBoundaryError:
    return ScanBoundaryError(ErrorCode.PATH_OUTSIDE_ROOT, message)


def scan_limit(message: str) -> ScanLimitError:
    return ScanLimitError(ErrorCode.COMPILE_LIMIT, message)


def detector_failure(message: str) -> DetectorError:
    return DetectorError(ErrorCode.INTERNAL, message)
