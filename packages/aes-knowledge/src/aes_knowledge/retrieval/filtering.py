"""Deterministic authority/status/type filtering before results are returned."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from aes_knowledge.retrieval.model.enums import AuthorityLevel


DEFAULT_EXCLUDED_STATUSES = {"REJECTED", "ARCHIVED", "REMOVED"}
DEFAULT_HIDDEN_STATUSES = {"REVIEW_REQUIRED", "GENERATED"}


@dataclass(frozen=True)
class FilterSpec:
    document_types: list[str] = field(default_factory=list)
    statuses: list[str] = field(default_factory=list)
    min_authority: int = 0
    max_authority: int = 8
    evidence_levels: list[str] = field(default_factory=list)
    rule_levels: list[str] = field(default_factory=list)
    profile: str = ""
    source_snapshot: str = ""
    release: str = ""
    language: str = ""
    include_candidates: bool = False
    include_deprecated: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "document_types": self.document_types,
            "statuses": self.statuses,
            "min_authority": self.min_authority,
            "max_authority": self.max_authority,
            "evidence_levels": self.evidence_levels,
            "rule_levels": self.rule_levels,
            "profile": self.profile,
            "source_snapshot": self.source_snapshot,
            "release": self.release,
            "language": self.language,
            "include_candidates": self.include_candidates,
            "include_deprecated": self.include_deprecated,
        }


def build_filter_spec(
    *,
    document_types: list[str] | None = None,
    statuses: list[str] | None = None,
    min_authority: int = 0,
    max_authority: int = 8,
    evidence_levels: list[str] | None = None,
    rule_levels: list[str] | None = None,
    profile: str = "",
    source_snapshot: str = "",
    release: str = "",
    language: str = "",
    include_candidates: bool = False,
    include_deprecated: bool = False,
) -> FilterSpec:
    return FilterSpec(
        document_types=list(document_types or []),
        statuses=list(statuses or []),
        min_authority=int(min_authority),
        max_authority=int(max_authority),
        evidence_levels=list(evidence_levels or []),
        rule_levels=list(rule_levels or []),
        profile=profile,
        source_snapshot=source_snapshot,
        release=release,
        language=language,
        include_candidates=include_candidates,
        include_deprecated=include_deprecated,
    )


def is_candidate_status(status: str) -> bool:
    return status in DEFAULT_HIDDEN_STATUSES or status in {
        "CANDIDATE",
        "PROPOSED",
        "DRAFT",
        "DISCOVERED",
        "REVIEW_REQUIRED",
        "EXPERIMENTAL",
    }


def filter_documents(
    docs: list[dict[str, Any]],
    spec: FilterSpec,
) -> list[dict[str, Any]]:
    """Deterministic filtering; never relies on the model or scores."""
    out: list[dict[str, Any]] = []
    for doc in docs:
        status = doc.get("status", "")
        authority = AuthorityLevel(doc.get("authority_level", "L0")).rank
        if status in DEFAULT_EXCLUDED_STATUSES:
            continue
        if not spec.include_candidates and status in DEFAULT_HIDDEN_STATUSES:
            continue
        if not spec.include_candidates and is_candidate_status(status) and authority < 5:
            continue
        if not spec.include_deprecated and status in {"DEPRECATED", "SUPERSEDED", "ARCHIVED"}:
            continue
        if spec.document_types and doc.get("document_type") not in spec.document_types:
            continue
        if spec.statuses and status not in spec.statuses:
            continue
        if authority < spec.min_authority or authority > spec.max_authority:
            continue
        if spec.evidence_levels and doc.get("evidence_level") not in spec.evidence_levels:
            continue
        if spec.rule_levels and doc.get("meta", {}).get("rule_level") not in spec.rule_levels:
            continue
        if spec.profile and spec.profile not in doc.get("meta", {}).get("profiles", []):
            continue
        if spec.source_snapshot and doc.get("source_snapshot") != spec.source_snapshot:
            continue
        if spec.release and doc.get("meta", {}).get("release") != spec.release:
            continue
        if spec.language and doc.get("language") and doc.get("language") != spec.language:
            continue
        out.append(doc)
    return out


def authority_misorder(
    results: list[dict[str, Any]],
    *,
    max_allowed_inversion: int = 0,
) -> list[str]:
    """Detect severe authority inversions: a L7+ result after a much lower one."""
    problems: list[str] = []
    prev_authority = 9
    for result in results:
        authority = AuthorityLevel(result.get("authority_level", "L0")).rank
        if result.get("group") == "exact":
            prev_authority = authority
            continue
        if prev_authority >= 7 and authority <= 2 and result.get("group") == "regular":
            problems.append(result.get("document_id", ""))
        prev_authority = authority
    return problems
