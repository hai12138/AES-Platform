"""Source adapters (S2: git + local git; extension boundary for S2+ sources)."""

from aes_book.adapters.base import FetchedTree, SourceAdapter, SourceStatusInfo
from aes_book.adapters.git import GitSourceAdapter
from aes_book.adapters.registry import SourceAdapterRegistry, default_registry

__all__ = [
    "SourceAdapter",
    "FetchedTree",
    "SourceStatusInfo",
    "GitSourceAdapter",
    "SourceAdapterRegistry",
    "default_registry",
]
