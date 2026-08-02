"""Extractor interface and registry."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any

from aes_knowledge.model import AtomCandidate, ContextWindow, KnowledgeType


class Extractor(ABC):
    extractor_id: str
    extractor_version: str
    atom_type: KnowledgeType

    @abstractmethod
    def extract(self, context: ContextWindow) -> list[AtomCandidate]:
        """Return zero or more deterministic candidates for the context."""


class ExtractorRegistry:
    def __init__(self) -> None:
        self._extractors: dict[str, Extractor] = {}

    def register(self, extractor: Extractor) -> None:
        if extractor.extractor_id in self._extractors:
            return
        self._extractors[extractor.extractor_id] = extractor

    def get(self, extractor_id: str) -> Extractor | None:
        return self._extractors.get(extractor_id)

    def all(self) -> list[Extractor]:
        return list(self._extractors.values())

    def by_type(self, atom_type: KnowledgeType) -> list[Extractor]:
        return [e for e in self._extractors.values() if e.atom_type is atom_type]


def block_text(context: ContextWindow) -> str:
    return str(context.primary_block.get("raw_content") or "")


def window_text(context: ContextWindow) -> str:
    return "\n".join(str(block.get("raw_content") or "") for block in context.window_blocks)


def normalize_signals(value: Any) -> list[str]:
    if isinstance(value, list):
        return [str(item).strip() for item in value if str(item).strip()]
    if value:
        return [str(value).strip()]
    return []
