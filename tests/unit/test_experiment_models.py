"""Unit tests: experiment models, upstream import, approvals."""

from __future__ import annotations

from datetime import datetime, timedelta

from aes_experiments.model import (
    ApprovalDecision,
    ApprovalOperation,
    ApprovalRecord,
    ExperimentManifest,
    GateDefinition,
    GateType,
    UpstreamImportKind,
    UpstreamStatus,
)
from aes_experiments.registry.upstream import (
    MAPPING_RULES_VERSION,
    import_upstream_status,
)


def test_upstream_mapping_passed() -> None:
    record = import_upstream_status(
        experiment_id="EXP-aab-4-1",
        raw="通过",
        source="docs/EXPERIMENT_STATUS.md",
        passed=True,
    )
    assert record.upstream_declared_status == UpstreamStatus.DECLARED_PASSED.value
    assert record.import_kind is UpstreamImportKind.DIRECT
    assert record.confidence >= 0.85
    assert record.aes_registry_status.value == "CANDIDATE"
    assert record.aes_latest_result is None


def test_upstream_mapping_unknown_requires_review() -> None:
    record = import_upstream_status(
        experiment_id="EXP-aab-4-1",
        raw="也许可以运行",
        source="docs/EXPERIMENT_STATUS.md",
    )
    assert record.upstream_declared_status == UpstreamStatus.REVIEW_REQUIRED.value
    assert record.import_kind is UpstreamImportKind.REVIEW_REQUIRED
    assert record.confidence == 0.0


def test_upstream_mapping_failed_overrides_pass_text() -> None:
    record = import_upstream_status(
        experiment_id="EXP-aab-4-1",
        raw="状态列写通过",
        source="status",
        passed=False,
    )
    assert record.upstream_declared_status == UpstreamStatus.DECLARED_FAILED.value


def test_manifest_roundtrip_and_hash() -> None:
    manifest = ExperimentManifest(
        experiment_id="EXP-aab-4-1",
        version=2,
        title="记忆实验",
        description="desc",
        chapter="第 4 章",
        source_snapshot_id="snap-1",
        source_path="book/chapter4.md",
        acceptance_gates=[
            GateDefinition(
                gate_id="gate-1",
                description="恢复率",
                gate_type=GateType.THRESHOLD,
                metric_id="recovery_rate",
                expected=0.8,
                operator=">=",
            )
        ],
    )
    restored = ExperimentManifest.from_dict(manifest.to_dict())
    assert restored == manifest
    assert restored.content_hash == manifest.content_hash
    assert manifest.hash_payload() == manifest.hash_payload()


def test_approval_expiry() -> None:
    now = datetime.now().astimezone().replace(tzinfo=None)
    active = ApprovalRecord(
        approval_id="ap-1",
        experiment_id="EXP-aab-4-1",
        manifest_version=1,
        operation=ApprovalOperation.ENABLE_NETWORK,
        scope="",
        requested_at=now,
        decision=ApprovalDecision.APPROVED,
        expires_at=now + timedelta(hours=1),
    )
    expired = ApprovalRecord(
        approval_id="ap-2",
        experiment_id="EXP-aab-4-1",
        manifest_version=1,
        operation=ApprovalOperation.ENABLE_NETWORK,
        scope="",
        requested_at=now - timedelta(hours=2),
        decision=ApprovalDecision.APPROVED,
        expires_at=now - timedelta(hours=1),
    )
    pending = ApprovalRecord(
        approval_id="ap-3",
        experiment_id="EXP-aab-4-1",
        manifest_version=1,
        operation=ApprovalOperation.ENABLE_NETWORK,
        scope="",
        requested_at=now,
        decision=ApprovalDecision.PENDING,
    )
    assert active.is_active(now) is True
    assert expired.is_active(now) is False
    assert pending.is_active(now) is False


def test_mapping_rules_version_stable() -> None:
    assert MAPPING_RULES_VERSION == "1"
