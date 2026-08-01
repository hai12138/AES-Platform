"""Source adapter registry."""

from __future__ import annotations

from aes_book.adapters.base import SourceAdapter
from aes_book.adapters.git import GitSourceAdapter
from aes_book.errors import SourceError
from aes_book.model import SourceKind
from aes_core.errors import ErrorCode


class SourceAdapterRegistry:
    def __init__(self) -> None:
        self._adapters: dict[SourceKind, SourceAdapter] = {}

    def register(self, adapter: SourceAdapter) -> None:
        for kind in adapter.supported_kinds:
            existing = self._adapters.get(kind)
            if existing is not None and type(existing) is not type(adapter):
                raise SourceError(
                    ErrorCode.SOURCE_INVALID,
                    f"adapter conflict for source kind {kind.value!r}",
                )
            self._adapters[kind] = adapter

    def get(self, kind: SourceKind) -> SourceAdapter | None:
        return self._adapters.get(kind)

    def require(self, kind: SourceKind) -> SourceAdapter:
        adapter = self.get(kind)
        if adapter is None:
            raise SourceError(
                ErrorCode.SOURCE_UNSUPPORTED,
                f"no adapter registered for source kind {kind.value!r}",
            )
        return adapter


def default_registry(runner=None) -> SourceAdapterRegistry:
    registry = SourceAdapterRegistry()
    registry.register(GitSourceAdapter(runner=runner))
    return registry
