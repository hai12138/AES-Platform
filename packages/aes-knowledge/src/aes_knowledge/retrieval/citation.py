"""Structured citation generation and source validation."""

from __future__ import annotations

from typing import Any, Callable

from aes_knowledge.retrieval.model.types import Citation
from aes_knowledge.retrieval.util import stable_id
from aes_knowledge.retrieval.version import CITATION_VERSION


BlockLookup = Callable[[str], dict[str, Any] | None]


class CitationBuilder:
    """Build citations from projections and validate them against source blocks."""

    def __init__(self, block_lookup: BlockLookup) -> None:
        self.block_lookup = block_lookup

    def build(
        self,
        document: dict[str, Any],
        *,
        index_snapshot_id: str,
        rank: int = 0,
    ) -> Citation:
        source_blocks = list(document.get("source_blocks", []))
        meta = document.get("meta", {})
        citation = Citation(
            citation_id=stable_id(
                "cit",
                index_snapshot_id,
                document.get("document_id", ""),
                str(rank),
                CITATION_VERSION,
                length=16,
            ),
            document_id=document.get("document_id", ""),
            entity_id=document.get("entity_id", ""),
            entity_version=document.get("entity_version", ""),
            document_type=document.get("document_type", ""),
            source_snapshot_id=document.get("source_snapshot", ""),
            source_file=meta.get("file_path", ""),
            source_block_ids=source_blocks,
            rule_id=str(meta.get("rule_id", "") or ""),
            experiment_id=str(meta.get("experiment_id", "") or ""),
            content_hash=document.get("content_hash", ""),
            citation_text=str(document.get("citation_text", "") or "")[:600],
        )
        citation = self._validate(citation, document)
        return citation

    def _validate(self, citation: Citation, document: dict[str, Any]) -> Citation:
        locations: list[dict[str, Any]] = []
        missing: list[str] = []
        text_ok = True
        citation_text = citation.citation_text
        for block_id in citation.source_block_ids:
            block = None
            try:
                block = self.block_lookup(block_id)
            except Exception:
                block = None
            if block is None:
                missing.append(block_id)
                continue
            locations.append(
                {
                    "block_id": block_id,
                    "file_path": block.get("file_path", ""),
                    "start_line": block.get("start_line"),
                    "end_line": block.get("end_line"),
                    "content_hash": block.get("content_hash"),
                }
            )
            raw = block.get("raw_content", "") or ""
            if citation_text and citation_text not in raw and citation_text not in (
                document.get("body", "") or ""
            ):
                text_ok = False
        governance_reference = (
            not citation.source_block_ids
            and (
                bool(citation.rule_id)
                or bool(citation.experiment_id)
                or document.get("document_type")
                in {"PROFILE", "STANDARD_RELEASE", "RULE_CANDIDATE"}
            )
        )
        valid = (not missing and bool(locations)) or (
            governance_reference and not missing
        )
        citation = Citation(
            citation_id=citation.citation_id,
            document_id=citation.document_id,
            entity_id=citation.entity_id,
            entity_version=citation.entity_version,
            document_type=citation.document_type,
            source_snapshot_id=citation.source_snapshot_id,
            source_file=citation.source_file or (
                locations[0].get("file_path", "") if locations else ""
            ),
            source_block_ids=citation.source_block_ids,
            source_locations=locations,
            rule_id=citation.rule_id,
            experiment_id=citation.experiment_id,
            content_hash=citation.content_hash,
            citation_text=citation_text,
            valid=valid and (text_ok or governance_reference),
            validation_reason=self._reason(
                missing,
                locations,
                text_ok,
                governance_reference=governance_reference,
            ),
        )
        return citation

    @staticmethod
    def _reason(
        missing: list[str],
        locations: list[dict[str, Any]],
        text_ok: bool,
        *,
        governance_reference: bool = False,
    ) -> str:
        if missing:
            return f"missing source blocks: {','.join(missing[:3])}"
        if not locations:
            return (
                "governance entity reference (no source blocks)"
                if governance_reference
                else "no source block locations"
            )
        if not text_ok:
            return "citation text not found in source content"
        return "ok"


def citation_snippet(document: dict[str, Any], max_chars: int = 300) -> str:
    text = document.get("citation_text") or document.get("body") or ""
    return text[:max_chars]
