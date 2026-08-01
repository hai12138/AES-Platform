"""Source Adapter abstraction.

The interface is the formal extension boundary for future sources: local
directories, web pages and documents can implement SourceAdapter with their own
kind and fetch strategy. ai-agent-book is a plain git Source Definition, not a
special case in the core.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path

from aes_book.model import SourceDefinition, SourceKind, SourceStatusInfo


@dataclass(frozen=True)
class FetchedTree:
    """A verified tree exported from the source at a fixed commit."""

    source_dir: Path
    commit_sha: str
    branch: str
    repository_url: str


class SourceAdapter(ABC):
    """Adapter contract: probe, validate, fetch, status."""

    supported_kinds: frozenset[SourceKind]

    @abstractmethod
    def probe(self, definition: SourceDefinition) -> bool:
        """Detect whether the source is reachable/usable without side effects."""

    @abstractmethod
    def validate_definition(self, definition: SourceDefinition) -> None:
        """Validate the definition; raise SourceError on invalid input."""

    @abstractmethod
    def fetch(self, definition: SourceDefinition, mirror_root: Path, dest_dir: Path) -> FetchedTree:
        """Fetch the pinned revision and export its tree into dest_dir.

        dest_dir must be created empty; on failure no usable tree is left behind
        (caller owns staging cleanup).
        """

    @abstractmethod
    def status(self, definition: SourceDefinition, mirror_root: Path) -> SourceStatusInfo:
        """Report the source status without mutating the mirror."""
