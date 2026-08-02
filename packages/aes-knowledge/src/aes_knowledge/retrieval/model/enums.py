"""Enums for the retrieval subsystem (S7)."""

from __future__ import annotations

from enum import Enum


class DocumentType(str, Enum):
    """Formal searchable object types."""

    SOURCE_BLOCK = "SOURCE_BLOCK"
    KNOWLEDGE_ATOM = "KNOWLEDGE_ATOM"
    EXPERIMENT = "EXPERIMENT"
    EXPERIMENT_RESULT = "EXPERIMENT_RESULT"
    RULE_CANDIDATE = "RULE_CANDIDATE"
    STANDARD_RULE = "STANDARD_RULE"
    PROFILE = "PROFILE"
    STANDARD_RELEASE = "STANDARD_RELEASE"


class AuthorityLevel(str, Enum):
    """L0-L8 authority hierarchy; never mixed as equal by default."""

    L0_SOURCE_BLOCK = "L0"
    L1_ATOM_CANDIDATE = "L1"
    L2_ATOM_ACCEPTED = "L2"
    L3_EXPERIMENT_UNREVIEWED = "L3"
    L4_EXPERIMENT_REVIEWED = "L4"
    L5_RULE_CANDIDATE = "L5"
    L6_RULE_EXPERIMENTAL = "L6"
    L7_RULE_STABLE = "L7"
    L8_RELEASE = "L8"

    @property
    def rank(self) -> int:
        return int(self.value[1:])


class QueryType(str, Enum):
    EXACT_ID_LOOKUP = "EXACT_ID_LOOKUP"
    RULE_SEARCH = "RULE_SEARCH"
    CONCEPT_SEARCH = "CONCEPT_SEARCH"
    SOURCE_SEARCH = "SOURCE_SEARCH"
    EXPERIMENT_SEARCH = "EXPERIMENT_SEARCH"
    PROFILE_SEARCH = "PROFILE_SEARCH"
    HOW_TO = "HOW_TO"
    COMPARISON = "COMPARISON"
    ANTI_PATTERN = "ANTI_PATTERN"
    TRACEABILITY = "TRACEABILITY"
    UNKNOWN = "UNKNOWN"


class IndexSnapshotStatus(str, Enum):
    BUILDING = "BUILDING"
    READY = "READY"
    PARTIAL = "PARTIAL"
    FAILED = "FAILED"
    SUPERSEDED = "SUPERSEDED"
    ARCHIVED = "ARCHIVED"


class IndexMemberStatus(str, Enum):
    ACTIVE = "ACTIVE"
    ARCHIVED = "ARCHIVED"
    REMOVED = "REMOVED"


class ResultSource(str, Enum):
    EXACT = "exact"
    SPARSE = "sparse"
    DENSE = "dense"
    FUSION = "fusion"
    RERANKED = "reranked"


class RetrievalLanguage(str, Enum):
    ZH = "zh"
    EN = "en"
    MIXED = "mixed"
    UNKNOWN = "unknown"


class RetrievalConfigName(str, Enum):
    EXACT_ONLY = "exact-only"
    BM25_ONLY = "bm25-only"
    DENSE_ONLY = "dense-only"
    HYBRID = "bm25+dense-rrf"
    HYBRID_RERANK = "bm25+dense-rrf+reranker"
