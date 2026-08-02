"""Typed errors for the retrieval subsystem."""

from __future__ import annotations

from aes_core.errors.base import AesError
from aes_core.errors.codes import ErrorCode


class RetrievalError(AesError):
    """Base retrieval error."""


class IndexBuildError(RetrievalError):
    """Index build/activation failure; old snapshots are never touched."""


class SnapshotNotFoundError(RetrievalError):
    """Requested index snapshot does not exist or is not READY."""


class VectorStoreUnavailableError(RetrievalError):
    """No vector store backend is available."""


class InvalidProjectionError(RetrievalError):
    """A projector returned a structurally invalid document."""


def index_build_error(message: str) -> IndexBuildError:
    return IndexBuildError(ErrorCode.SNAPSHOT_INTEGRITY, message)


def snapshot_not_found(message: str) -> SnapshotNotFoundError:
    return SnapshotNotFoundError(ErrorCode.SNAPSHOT_NOT_FOUND, message)


def vector_store_unavailable(message: str) -> VectorStoreUnavailableError:
    return VectorStoreUnavailableError(ErrorCode.PROVIDER_UNAVAILABLE, message)


def invalid_projection(message: str) -> InvalidProjectionError:
    return InvalidProjectionError(ErrorCode.COMPILE_INVALID, message)
