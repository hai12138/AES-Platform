"""Context Assembly: build extraction windows without crossing sections."""

from __future__ import annotations

from dataclasses import dataclass, field

from aes_knowledge.model import ContextWindow
from aes_knowledge.version import CONTEXT_VERSION

EXTRACTABLE_BLOCK_TYPES = {
    "HEADING",
    "PARAGRAPH",
    "LIST",
    "LIST_ITEM",
    "TABLE",
    "CODE_BLOCK",
    "QUOTE",
    "EXPERIMENT_DECLARATION",
    "EXPERIMENT_STEP",
    "METRIC_DECLARATION",
    "EXTERNAL_REPOSITORY_REFERENCE",
    "LINK_REFERENCE",
    "LICENSE_REFERENCE",
    "OTHER",
}
STRUCTURAL_TYPES = {"DOCUMENT", "SECTION", "TABLE_ROW"}


@dataclass(frozen=True)
class AssemblyLimits:
    max_blocks: int = 16
    max_chars: int = 32 * 1024


@dataclass
class BlockIndex:
    by_id: dict[str, dict[str, object]] = field(default_factory=dict)
    by_document: dict[str, list[dict[str, object]]] = field(default_factory=dict)
    document_meta: dict[str, dict[str, object]] = field(default_factory=dict)

    @classmethod
    def build(cls, blocks: list[dict[str, object]], documents: list[dict[str, object]]) -> "BlockIndex":
        index = cls()
        for block in blocks:
            index.by_id[block["id"]] = block
            index.by_document.setdefault(block["document_id"], []).append(block)
        for document in documents:
            index.document_meta[document["document_id"]] = document
        return index


class ContextAssembler:
    """Versioned, deterministic context assembly."""

    def __init__(self, limits: AssemblyLimits | None = None) -> None:
        self.limits = limits or AssemblyLimits()

    def assemble(
        self,
        block: dict[str, object],
        index: BlockIndex,
    ) -> ContextWindow:
        document = index.document_meta.get(block["document_id"] or "")
        ordered = index.by_document.get(block["document_id"] or "", [])
        try:
            position = ordered.index(block)
        except ValueError:
            position = 0
        heading_path = list(block.get("heading_path") or [])

        # Section boundary: window must stay within the same heading path
        # (or the preamble before the first heading).
        window: list[dict[str, object]] = []
        total_chars = 0

        def _fits(candidate: dict[str, object]) -> bool:
            nonlocal total_chars
            return total_chars + _block_chars(candidate) <= self.limits.max_chars

        def _same_section(candidate: dict[str, object]) -> bool:
            candidate_path = candidate.get("heading_path") or []
            if not heading_path:
                return not candidate_path
            return candidate_path[: len(heading_path)] == heading_path[: len(candidate_path)]

        for offset in range(1, self.limits.max_blocks):
            added = 0
            for candidate in (ordered[position - offset] if position - offset >= 0 else None,
                              ordered[position + offset] if position + offset < len(ordered) else None):
                if candidate is None or candidate["id"] == block["id"]:
                    continue
                if not _same_section(candidate):
                    continue
                if len(window) >= self.limits.max_blocks:
                    break
                if _fits(candidate):
                    window.append(candidate)
                    total_chars += _block_chars(candidate)
                    added += 1
            if added == 0:
                break

        window.sort(key=lambda item: item.get("ordinal", 0))
        return ContextWindow(
            primary_block=block,
            window_blocks=window,
            title_path=heading_path,
            document=document,
            context_version=CONTEXT_VERSION,
            total_chars=total_chars,
        )


def _block_chars(block: dict[str, object]) -> int:
    return len(str(block.get("raw_content") or "")) + len(str(block.get("meta") or {}))


def is_extractable(block: dict[str, object]) -> bool:
    block_type = block.get("block_type") or ""
    if block_type in STRUCTURAL_TYPES:
        return False
    return block_type in EXTRACTABLE_BLOCK_TYPES
