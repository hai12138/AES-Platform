"""S7 index lifecycle: build, idempotency, incremental, rebuild, rollback."""

from __future__ import annotations

from pathlib import Path

import pytest

from aes_knowledge.retrieval.errors import IndexBuildError
from tests.fixtures.retrieval_helpers import build_retrieval_harness


def test_build_creates_ready_snapshot(tmp_path: Path) -> None:
    harness = build_retrieval_harness(tmp_path)
    report = harness["indexer"].build(harness["projectors"])
    assert report["status"] == "READY"
    assert report["document_count"] > 0
    assert report["document_type_counts"].get("STANDARD_RULE", 0) >= 3
    assert report["document_type_counts"].get("PROFILE", 0) >= 10
    snapshot = harness["retrieval_repository"].get_snapshot(report["snapshot_id"])
    assert snapshot["status"] == "READY"
    assert snapshot["content_hash"]
    assert snapshot["tokenizer_version"] == "cjk-char-v1"
    assert snapshot["projection_version"] == "p1"
    assert harness["retrieval_repository"].active_snapshot_id() == report["snapshot_id"]
    harness["handle"].close()


def test_rebuild_is_idempotent_same_snapshot(tmp_path: Path) -> None:
    harness = build_retrieval_harness(tmp_path)
    first = harness["indexer"].build(harness["projectors"])
    second = harness["indexer"].build(harness["projectors"])
    assert first["snapshot_id"] == second["snapshot_id"]
    assert second["reused_count"] == first["document_count"]
    assert second["changed_count"] == 0
    harness["handle"].close()


def test_incremental_reuses_unchanged_documents(tmp_path: Path) -> None:
    harness = build_retrieval_harness(tmp_path)
    first = harness["indexer"].build(harness["projectors"])
    # Add one new rule and rebuild incrementally.
    _insert_extra_rule(harness)
    second = harness["indexer"].build(harness["projectors"], incremental=True)
    assert second["snapshot_id"] != first["snapshot_id"]
    assert second["changed_count"] >= 1
    assert second["reused_count"] >= first["document_count"] - 1
    assert second["incremental"] is True
    assert second["based_on_snapshot"] == first["snapshot_id"]
    harness["handle"].close()


def test_full_rebuild_consistent_with_incremental(tmp_path: Path) -> None:
    harness = build_retrieval_harness(tmp_path)
    first = harness["indexer"].build(harness["projectors"])
    incremental = harness["indexer"].build(harness["projectors"], incremental=True)
    full = harness["indexer"].build(harness["projectors"], full_rebuild=True)
    assert incremental["document_count"] == full["document_count"]
    inc_docs = harness["retrieval_repository"].member_document_ids(
        incremental["snapshot_id"]
    )
    full_docs = harness["retrieval_repository"].member_document_ids(full["snapshot_id"])
    assert inc_docs == full_docs
    harness["handle"].close()


def test_status_activation_and_rollback(tmp_path: Path) -> None:
    harness = build_retrieval_harness(tmp_path)
    first = harness["indexer"].build(harness["projectors"])
    _insert_extra_rule(harness)
    second = harness["indexer"].build(harness["projectors"])
    status = harness["indexer"].status()
    assert status["active_snapshot_id"] == second["snapshot_id"]
    # Explicitly re-activate the older snapshot and roll back to it.
    activated = harness["indexer"].activate(first["snapshot_id"])
    assert activated["activated"] is True
    assert harness["retrieval_repository"].active_snapshot_id() == first["snapshot_id"]
    rolled = harness["indexer"].rollback()
    assert rolled["rolled_back_from"] == first["snapshot_id"]
    harness["handle"].close()


def test_index_validate_reports_consistency(tmp_path: Path) -> None:
    harness = build_retrieval_harness(tmp_path)
    report = harness["indexer"].build(harness["projectors"])
    validation = harness["indexer"].index_validate(report["snapshot_id"])
    assert validation["valid"] is True
    assert validation["issues"] == []
    harness["handle"].close()


def test_build_failure_keeps_old_snapshot(tmp_path: Path) -> None:
    harness = build_retrieval_harness(tmp_path)
    first = harness["indexer"].build(harness["projectors"])

    class Boom:
        def project_all(self):
            raise RuntimeError("projector boom")

    with pytest.raises(IndexBuildError):
        harness["indexer"].build([Boom()])
    # The build aborts before any snapshot record is created; the old READY
    # snapshot stays active and untouched.
    status = harness["indexer"].status()
    assert status["active_snapshot_id"] == first["snapshot_id"]
    snapshots = harness["retrieval_repository"].list_snapshots()
    assert len(snapshots) == 1
    assert snapshots[0]["status"] == "READY"
    assert snapshots[0]["snapshot_id"] == first["snapshot_id"]
    harness["handle"].close()


def test_sparse_and_dense_metadata_registered(tmp_path: Path) -> None:
    harness = build_retrieval_harness(tmp_path)
    report = harness["indexer"].build(harness["projectors"])
    sparse = harness["retrieval_repository"].get_sparse_index(report["snapshot_id"])
    dense = harness["retrieval_repository"].get_dense_index(report["snapshot_id"])
    assert sparse is not None and sparse["row_count"] == report["document_count"]
    assert dense is not None and dense["dimension"] == 1024
    assert dense["row_count"] == report["document_count"]
    harness["handle"].close()


def _insert_extra_rule(harness) -> None:
    from datetime import datetime

    from aes_standards.storage.models import StandardRuleModel

    now = datetime.now().astimezone().replace(tzinfo=None)
    with harness["handle"].session() as session:
        session.add(
            StandardRuleModel(
                id="AES-600-099",
                rule_id="AES-600-099",
                current_version="1.0.0",
                title="危险写操作需要明确授权",
                description="危险写操作需要明确授权。",
                level="MUST",
                status="STABLE",
                domain="AES-600",
                category="security",
                requirement="危险写操作需要明确授权。",
                rationale="防止未授权修改。",
                risk="数据损坏。",
                remediation="写入前授权。",
                verification="{}",
                evidence_level="E3",
                provenance="{}",
                content_hash="rule-write-auth-001",
                reviewed_at=now,
                created_at=now,
                updated_at=now,
            )
        )
