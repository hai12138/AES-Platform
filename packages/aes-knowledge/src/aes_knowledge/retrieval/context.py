"""Context Assembly: ordered, budgeted, deduplicated context packages."""

from __future__ import annotations

from typing import Any

from aes_knowledge.retrieval.model.enums import AuthorityLevel
from aes_knowledge.retrieval.model.types import ContextPackage, SearchResult
from aes_knowledge.retrieval.version import CONTEXT_VERSION


TOKENS_PER_CHAR = 0.35  # conservative CJK/ASCII mixed heuristic

CANDIDATE_LEVELS = {
    AuthorityLevel.L1_ATOM_CANDIDATE,
    AuthorityLevel.L3_EXPERIMENT_UNREVIEWED,
    AuthorityLevel.L5_RULE_CANDIDATE,
}


def estimate_tokens(text: str) -> int:
    return max(1, int(len(text) * TOKENS_PER_CHAR))


class ContextAssembler:
    """Assemble search results into a structured, budget-limited context.

    Order is always: formal rules -> accepted knowledge -> experiment evidence
    -> raw source.  Truncation happens at knowledge-unit boundaries and never
    in the middle of a rule statement.
    """

    SECTION_ORDER = [
        ("formal_rules", {AuthorityLevel.L7_RULE_STABLE, AuthorityLevel.L8_RELEASE}),
        ("accepted_knowledge", {AuthorityLevel.L2_ATOM_ACCEPTED, AuthorityLevel.L4_EXPERIMENT_REVIEWED}),
        ("experiment_evidence", {AuthorityLevel.L3_EXPERIMENT_UNREVIEWED}),
        ("raw_source", {AuthorityLevel.L0_SOURCE_BLOCK}),
    ]

    def assemble(
        self,
        results: list[SearchResult],
        *,
        task: str,
        budget_tokens: int,
        include_raw: bool = True,
        include_experiments: bool = True,
        include_candidates: bool = False,
        type_quotas: dict[str, int] | None = None,
    ) -> ContextPackage:
        quotas = dict(type_quotas or {})
        sections: list[dict[str, Any]] = []
        used = 0
        emitted: set[str] = set()
        emitted_results: list[SearchResult] = []
        ordered = sorted(
            results,
            key=lambda result: self._section_index(result.authority_level),
        )
        for section_name, levels in self.SECTION_ORDER:
            if section_name == "raw_source" and not include_raw:
                continue
            if section_name == "experiment_evidence" and not include_experiments:
                continue
            entries: list[dict[str, Any]] = []
            for result in ordered:
                if result.authority_level not in levels:
                    continue
                if result.document_id in emitted:
                    continue
                if (
                    not include_candidates
                    and result.authority_level in CANDIDATE_LEVELS
                ):
                    continue
                doc_type = result.document_type.value
                quota = quotas.get(doc_type)
                if quota is not None:
                    counted = sum(
                        1
                        for entry in entries
                        if entry.get("document_type") == doc_type
                    )
                    if counted >= quota:
                        continue
                text = self._render(result)
                tokens = estimate_tokens(text)
                if used + tokens > budget_tokens and entries:
                    break
                if used + tokens > budget_tokens:
                    continue
                entries.append(
                    {
                        "document_id": result.document_id,
                        "document_type": doc_type,
                        "authority_level": result.authority_level.value,
                        "status": result.status,
                        "title": result.title,
                        "heading_path": result.heading_path,
                        "text": text,
                        "citation": (
                            result.citation.to_dict() if result.citation else None
                        ),
                    }
                )
                used += tokens
                emitted.add(result.document_id)
                emitted_results.append(result)
            if entries:
                sections.append({"section": section_name, "entries": entries})
        return ContextPackage(
            task=task,
            budget_tokens=budget_tokens,
            used_tokens=used,
            sections=sections,
            results=emitted_results,
        )

    @staticmethod
    def _section_index(authority: AuthorityLevel) -> int:
        for index, (_name, levels) in enumerate(ContextAssembler.SECTION_ORDER):
            if authority in levels:
                return index
        return len(ContextAssembler.SECTION_ORDER)

    @staticmethod
    def _render(result: SearchResult) -> str:
        parts = [f"标题: {result.title}"]
        if result.heading_path:
            parts.append(f"章节: {result.heading_path}")
        if result.status:
            parts.append(f"状态: {result.status}")
        if result.evidence_level:
            parts.append(f"证据等级: {result.evidence_level}")
        if result.excerpt:
            parts.append(f"内容: {result.excerpt}")
        return "\n".join(parts)


__all__ = ["ContextAssembler", "estimate_tokens", "CONTEXT_VERSION"]
