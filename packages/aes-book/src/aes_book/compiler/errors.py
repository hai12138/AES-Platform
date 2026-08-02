"""Book Compiler error types."""

from __future__ import annotations

from aes_book.errors import SourceError
from aes_core.errors import ErrorCode


class CompileError(SourceError):
    pass


class CompileLimitError(CompileError):
    pass


class CompileNotFoundError(CompileError):
    def __init__(self, message: str) -> None:
        super().__init__(ErrorCode.SNAPSHOT_NOT_FOUND, message)
