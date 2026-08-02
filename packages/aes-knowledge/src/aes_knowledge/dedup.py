"""Deduplication and conflict detection (no vector similarity in S4)."""

from __future__ import annotations

from dataclasses import dataclass

from aes_knowledge.model import AtomCandidate, DedupKind, KnowledgeAtom


@dataclass(frozen=True)
class DedupResult:
    kind: DedupKind
    existing: KnowledgeAtom | None = None
    note: str = ""


def character_bigrams(text: str) -> set[str]:
    normalized = " ".join(text.lower().split())
    return {normalized[index : index + 2] for index in range(len(normalized) - 1)}


def jaccard(a: str, b: str) -> float:
    left = character_bigrams(a)
    right = character_bigrams(b)
    if not left or not right:
        return 0.0
    return len(left & right) / len(left | right)


def similarity(a: str, b: str) -> float:
    return jaccard(a, b)


def dedup_candidate(
    candidate: AtomCandidate,
    existing_atoms: list[KnowledgeAtom],
    *,
    near_threshold: float = 0.88,
) -> DedupResult:
    """Classify a candidate against existing atoms deterministically.

    EXACT (content_hash equal) and NORMALIZED duplicates are safe to skip;
    anything near-duplicate or conflicting must go to REVIEW_REQUIRED.
    """
    for existing in existing_atoms:
        if existing.content_hash == candidate.content_hash:
            return DedupResult(DedupKind.EXACT, existing, "identical content hash")
        if _normalized_duplicate(candidate, existing):
            return DedupResult(DedupKind.NORMALIZED, existing, "normalized duplicate")
        if candidate.atom_type is existing.atom_type:
            statement_sim = similarity(candidate.statement, existing.statement)
            title_sim = similarity(candidate.title, existing.title)
            if statement_sim >= near_threshold and title_sim >= near_threshold:
                return DedupResult(DedupKind.NEAR, existing, "near duplicate statement/title")
            if title_sim >= 0.75 and statement_sim < 0.65:
                return DedupResult(DedupKind.CONFLICT, existing, "same title, contradicting statement")
    return DedupResult(DedupKind.SUPPLEMENTARY)


def _normalized_duplicate(candidate: AtomCandidate, existing: KnowledgeAtom) -> bool:
    return (
        candidate.atom_type is existing.atom_type
        and _semantic(candidate.statement) == _semantic(existing.statement)
        and _semantic(candidate.title) == _semantic(existing.title)
    )


def _semantic(value: str) -> str:
    import unicodedata

    return unicodedata.normalize("NFC", "".join(value.lower().split()))
