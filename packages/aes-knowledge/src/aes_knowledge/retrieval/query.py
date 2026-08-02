"""Deterministic query understanding (no model required)."""

from __future__ import annotations

import re
import unicodedata
from typing import Any

from aes_knowledge.retrieval.model.enums import (
    DocumentType,
    QueryType,
    RetrievalLanguage,
)
from aes_knowledge.retrieval.model.types import QueryAnalysis
from aes_knowledge.retrieval.tokenizer import detect_language
from aes_knowledge.retrieval.util import semantic_normalize


_RULE_ID_RE = re.compile(r"\bAES-\d{3,4}-\d{3}\b", re.IGNORECASE)
_CANDIDATE_ID_RE = re.compile(r"\bCAND-\d+\b", re.IGNORECASE)
_DATASET_ID_RE = re.compile(r"\bDS-\d+\b", re.IGNORECASE)
_SNAPSHOT_ID_RE = re.compile(r"\bSNAP-[0-9a-f]{8,}\b", re.IGNORECASE)
_EXPERIMENT_ID_RE = re.compile(r"\bEXP-[0-9A-Za-z-]+", re.IGNORECASE)
_SOURCE_BLOCK_ID_RE = re.compile(r"\bblk:[0-9a-zA-Z:-]+")
_COMMIT_SHA_RE = re.compile(r"\b[0-9a-f]{7,40}\b")
_PROFILE_ID_RE = re.compile(r"\b(base-agent|conversational-agent|rag-agent|tool-agent|"
                             r"workflow-agent|coding-agent|realtime-agent|"
                             r"multimodal-agent|multi-agent|high-risk-agent)\b")
_RULE_VERSION_RE = re.compile(r"\bv\d+\.\d+\.\d+\b", re.IGNORECASE)


def _has_any(text: str, terms: list[str]) -> bool:
    """CJK-safe keyword check: substring for CJK terms, word-boundary for ASCII."""
    for term in terms:
        if term.isascii():
            if re.search(rf"\b{re.escape(term)}\b", text):
                return True
        elif term in text:
            return True
    return False


class QueryAnalyzer:
    """Classify queries and extract exact identifiers/filters deterministically."""

    def analyze(
        self,
        query: str,
        *,
        user_filters: dict[str, Any] | None = None,
        include_candidates: bool = False,
        include_deprecated: bool = False,
    ) -> QueryAnalysis:
        normalized = semantic_normalize(query)
        exact: list[str] = []
        for pattern in (
            _RULE_ID_RE,
            _CANDIDATE_ID_RE,
            _DATASET_ID_RE,
            _SNAPSHOT_ID_RE,
            _EXPERIMENT_ID_RE,
            _SOURCE_BLOCK_ID_RE,
        ):
            exact.extend(match.group(0).upper() for match in pattern.finditer(query))
        if not exact:
            for match in _COMMIT_SHA_RE.finditer(query):
                candidate = match.group(0)
                if len(candidate) >= 7 and candidate.isdigit() is False:
                    exact.append(candidate.lower())

        profile_ids = [match.group(1) for match in _PROFILE_ID_RE.finditer(query)]
        rule_versions = [match.group(0).upper() for match in _RULE_VERSION_RE.finditer(query)]
        filters = dict(user_filters or {})
        if profile_ids:
            filters.setdefault("profile", profile_ids)
        if rule_versions:
            filters.setdefault("rule_version", rule_versions)

        query_type = self._classify(normalized, exact, profile_ids)
        target_types = self._target_types(query_type, normalized)
        keywords = self._keywords(query)
        language = RetrievalLanguage(detect_language(query))
        authority = self._authority_requirement(normalized)
        return QueryAnalysis(
            query_type=query_type,
            normalized_query=normalized,
            exact_identifiers=exact,
            keywords=keywords,
            filters=filters,
            target_document_types=target_types,
            authority_requirement=authority,
            language=language,
            include_candidates=include_candidates,
            include_deprecated=include_deprecated,
        )

    @staticmethod
    def _classify(
        normalized: str, exact: list[str], profile_ids: list[str]
    ) -> QueryType:
        lowered = normalized.lower()
        if exact:
            return QueryType.EXACT_ID_LOOKUP
        if profile_ids or _has_any(lowered, ["profile", "画像", "配置模板"]):
            return QueryType.PROFILE_SEARCH
        if _has_any(lowered, ["trace", "追溯", "provenance", "来源证明", "cite", "引用"]):
            return QueryType.TRACEABILITY
        if _has_any(lowered, ["experiment", "实验"]):
            return QueryType.EXPERIMENT_SEARCH
        if _has_any(lowered, ["rule", "规则", "规范", "must", "should", "shall"]):
            return QueryType.RULE_SEARCH
        if _has_any(lowered, ["source", "来源", "章节", "chapter", "原文"]):
            return QueryType.SOURCE_SEARCH
        if _has_any(lowered, ["how to", "how-to", "如何", "怎么", "步骤", "procedure", "流程"]):
            return QueryType.HOW_TO
        if _has_any(lowered, ["compare", "comparison", "对比", "比较", "versus", "区别"]):
            return QueryType.COMPARISON
        if _has_any(
            lowered,
            ["anti-pattern", "antipattern", "反模式", "避免", "不要", "禁止", "bad practice"],
        ):
            return QueryType.ANTI_PATTERN
        if _has_any(lowered, ["concept", "概念", "是什么", "what is"]):
            return QueryType.CONCEPT_SEARCH
        return QueryType.UNKNOWN

    @staticmethod
    def _target_types(query_type: QueryType, normalized: str) -> list[str]:
        lowered = normalized.lower()
        if query_type == QueryType.RULE_SEARCH:
            return [DocumentType.STANDARD_RULE.value, DocumentType.RULE_CANDIDATE.value]
        if query_type == QueryType.PROFILE_SEARCH:
            return [DocumentType.PROFILE.value]
        if query_type == QueryType.EXPERIMENT_SEARCH:
            return [DocumentType.EXPERIMENT.value, DocumentType.EXPERIMENT_RESULT.value]
        if query_type == QueryType.SOURCE_SEARCH:
            return [DocumentType.SOURCE_BLOCK.value]
        if query_type == QueryType.TRACEABILITY:
            return [
                DocumentType.STANDARD_RULE.value,
                DocumentType.KNOWLEDGE_ATOM.value,
                DocumentType.SOURCE_BLOCK.value,
            ]
        if "release" in lowered or "标准版本" in lowered:
            return [DocumentType.STANDARD_RELEASE.value]
        return []

    @staticmethod
    def _authority_requirement(normalized: str) -> str:
        lowered = normalized.lower()
        if _has_any(lowered, ["must", "shall", "强制", "必须"]):
            return "L7"
        if _has_any(lowered, ["should", "建议", "应当"]):
            return "L2"
        if _has_any(lowered, ["candidate", "候选", "草案", "proposed"]):
            return "L1"
        return ""

    @staticmethod
    def _keywords(query: str) -> list[str]:
        text = unicodedata.normalize("NFC", query).lower()
        tokens = re.findall(r"[^\W_]+(?:[-\w]*[^\W_]+)*", text, flags=re.UNICODE)
        stop = {
            "the", "a", "an", "of", "to", "and", "or", "for", "in", "on",
            "的", "了", "是", "与", "和", "在", "如何", "怎么", "什么",
        }
        return [token for token in tokens if token not in stop][:24]
