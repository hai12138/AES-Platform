"""Upstream experiment status import (raw text -> mapped AES status)."""

from __future__ import annotations

import re

from aes_experiments.model import (
    PreparationStatus,
    RegistryStatus,
    ResultStatus,
    UpstreamImportKind,
    UpstreamStatus,
    UpstreamStatusRecord,
)

MAPPING_RULES_VERSION = "1"

_PASSED_POS = ("通过", "完成", "passed", "pass", "done", "已复现")
_PASSED_NEG = ("未通过", "失败", "failed", "not passed")
_FAILED_POS = ("失败", "未通过", "failed", "not passed")
_PLANNED_POS = ("计划", "规划", "planned", "todo", "待办", "未开始", "进行中", "in progress")
_PARTIAL_POS = ("部分", "partial", "部分通过")
_NOT_REPRO_POS = ("不可复现", "无法复现", "not reproducible", "cannot reproduce")


def _map_text(raw: str) -> tuple[UpstreamStatus, float, UpstreamImportKind]:
    """Map upstream raw status text to an AES-interpreted status.

    Returns (status, confidence, import_kind).  Ambiguous or unknown text maps
    to REVIEW_REQUIRED with low confidence; it is never treated as evidence.
    """
    text = (raw or "").strip().lower()
    if not text:
        return UpstreamStatus.REVIEW_REQUIRED, 0.0, UpstreamImportKind.REVIEW_REQUIRED

    passed_hits = sum(1 for token in _PASSED_POS if token in text)
    failed_hits = sum(1 for token in _FAILED_POS if token in text)
    planned_hits = sum(1 for token in _PLANNED_POS if token in text)
    partial_hits = sum(1 for token in _PARTIAL_POS if token in text)
    not_repro_hits = sum(1 for token in _NOT_REPRO_POS if token in text)

    if passed_hits and not failed_hits and not partial_hits and not planned_hits:
        return UpstreamStatus.DECLARED_PASSED, 0.9, UpstreamImportKind.DIRECT
    if failed_hits and not passed_hits:
        return UpstreamStatus.DECLARED_FAILED, 0.9, UpstreamImportKind.DIRECT
    if partial_hits:
        return UpstreamStatus.DECLARED_PARTIAL, 0.8, UpstreamImportKind.MAPPED
    if not_repro_hits:
        return UpstreamStatus.DECLARED_NOT_REPRODUCIBLE, 0.8, UpstreamImportKind.MAPPED
    if planned_hits:
        return UpstreamStatus.DECLARED_PLANNED, 0.7, UpstreamImportKind.MAPPED
    return UpstreamStatus.REVIEW_REQUIRED, 0.0, UpstreamImportKind.REVIEW_REQUIRED


def import_upstream_status(
    *,
    experiment_id: str,
    raw: str,
    source: str,
    directory_exists: bool | None = None,
    deps_installable: bool | None = None,
    runnable: bool | None = None,
    passed: bool | None = None,
) -> UpstreamStatusRecord:
    """Build an UpstreamStatusRecord from raw upstream text + S2 dimensions.

    The four dimensions are registered separately (never merged); the declared
    status is only ever a declaration, never AES evidence.
    """
    status, confidence, kind = _map_text(raw)
    raw_repr = raw or ""
    if passed is False:
        status = UpstreamStatus.DECLARED_FAILED
        confidence = max(confidence, 0.85)
        kind = UpstreamImportKind.MAPPED
    elif runnable is False:
        status = UpstreamStatus.DECLARED_UNKNOWN
        confidence = 0.5
        kind = UpstreamImportKind.AMBIGUOUS
    if status is UpstreamStatus.REVIEW_REQUIRED:
        confidence = 0.0
    record = UpstreamStatusRecord(
        experiment_id=experiment_id,
        upstream_declared_status=status.value,
        upstream_status_raw=raw_repr,
        upstream_status_source=source,
        aes_registry_status=RegistryStatus.CANDIDATE,
        aes_preparation_status=PreparationStatus.NOT_PREPARED,
        aes_latest_result=None,
        import_kind=kind,
        mapping_rule_id=f"upstream-map-{MAPPING_RULES_VERSION}",
        confidence=confidence,
    )
    return record


def declared_status_to_result_status(status: UpstreamStatus) -> ResultStatus | None:
    """Map an upstream declaration to a ResultStatus only when unambiguous.

    The result is never stored as AES evidence; this is used only for
    display/reporting of the upstream declaration.
    """
    mapping = {
        UpstreamStatus.DECLARED_PASSED: ResultStatus.PASSED,
        UpstreamStatus.DECLARED_FAILED: ResultStatus.FAILED,
        UpstreamStatus.DECLARED_PARTIAL: ResultStatus.PARTIAL,
        UpstreamStatus.DECLARED_NOT_REPRODUCIBLE: ResultStatus.NOT_REPRODUCIBLE,
    }
    return mapping.get(status)


def status_file_keywords() -> list[str]:
    """Keyword summary used in reports/docs (no runtime dependency)."""
    return sorted(
        set(_PASSED_POS) | set(_FAILED_POS) | set(_PLANNED_POS)
        | set(_PARTIAL_POS) | set(_NOT_REPRO_POS)
    )
