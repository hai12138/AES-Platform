"""Integration tests: discovery, registry lifecycle, approvals, preparation."""

from __future__ import annotations

import pytest

from aes_experiments.errors import ApprovalRequiredError, ExperimentNotFoundError
from aes_experiments.model import PreparationStatus, RegistryStatus

from tests.fixtures.experiment_helpers import build_experiment_harness


def test_discovery_finds_declarations_dynamically(tmp_path) -> None:  # noqa: ANN001
    harness = build_experiment_harness(tmp_path)
    result = harness["service"].discover(harness["compile_run"])
    assert result["created"] >= 3  # 4-1, 4-2, 5-1
    candidates = harness["service"].candidates(compile_run_id=harness["compile_run"])
    ids = {candidate["experiment_id"] for candidate in candidates}
    assert any("EXP-" in experiment_id for experiment_id in ids)
    assert any("4-1" in experiment_id for experiment_id in ids)
    candidate_41 = next(
        candidate for candidate in candidates if candidate["experiment_number"] == "4-1"
    )
    assert candidate_41["missing_fields"] == []
    assert candidate_41["upstream"]["upstream_declared_status"] == "DECLARED_PASSED"


def test_discovery_is_idempotent(tmp_path) -> None:  # noqa: ANN001
    harness = build_experiment_harness(tmp_path)
    first = harness["service"].discover(harness["compile_run"])
    second = harness["service"].discover(harness["compile_run"])
    assert first["created"] >= 3
    assert second["created"] == 0
    assert second["reused"] == first["created"]


def test_register_and_lifecycle(tmp_path) -> None:  # noqa: ANN001
    harness = build_experiment_harness(tmp_path)
    harness["service"].discover(harness["compile_run"])
    candidates = harness["service"].candidates()
    candidate = next(
        item for item in candidates if item["experiment_number"] == "4-1"
    )
    registered = harness["service"].register(candidate["candidate_id"], reason="ok")
    assert registered["registry_status"] == "REGISTERED"
    status = harness["service"].status(registered["experiment_id"])
    assert status["registry_status"] == "REGISTERED"
    assert status["preparation_status"] == "NOT_PREPARED"

    prepared = harness["service"].prepare(registered["experiment_id"])
    assert prepared["preparation_status"] == "READY"

    superseded = harness["service"].supersede(registered["experiment_id"], reason="v2")
    assert superseded["registry_status"] == "SUPERSEDED"
    archived = harness["service"].archive(registered["experiment_id"], reason="done")
    assert archived["registry_status"] == "ARCHIVED"


def test_reject_candidate(tmp_path) -> None:  # noqa: ANN001
    harness = build_experiment_harness(tmp_path)
    harness["service"].discover(harness["compile_run"])
    candidates = harness["service"].candidates()
    rejected = harness["service"].reject(candidates[0]["candidate_id"], reason="not applicable")
    assert rejected["registry_status"] == "REJECTED"


def test_duplicate_register_blocked(tmp_path) -> None:  # noqa: ANN001
    harness = build_experiment_harness(tmp_path)
    harness["service"].discover(harness["compile_run"])
    candidate = next(
        item for item in harness["service"].candidates() if item["experiment_number"] == "4-1"
    )
    harness["service"].register(candidate["candidate_id"], reason="ok")
    with pytest.raises(Exception):
        harness["service"].register(candidate["candidate_id"], reason="again")


def test_unknown_experiment_raises(tmp_path) -> None:  # noqa: ANN001
    harness = build_experiment_harness(tmp_path)
    with pytest.raises(ExperimentNotFoundError):
        harness["service"].status("EXP-nope-1")


def test_approval_flow(tmp_path) -> None:  # noqa: ANN001
    harness = build_experiment_harness(tmp_path)
    harness["service"].discover(harness["compile_run"])
    candidate = next(
        item for item in harness["service"].candidates() if item["experiment_number"] == "4-1"
    )
    registered = harness["service"].register(
        candidate["candidate_id"],
        reason="ok",
        experiment_type="EXTERNAL_REPRODUCTION",
        run_steps=[["python", "-c", "print('x')"]],
    )
    pending = harness["service"].list_approvals(registered["experiment_id"], pending_only=True)
    assert pending == []
    requested = harness["service"].request_approval(
        registered["experiment_id"], "CLONE_EXTERNAL", reason="need clone"
    )
    assert requested["decision"] == "PENDING"
    approved = harness["service"].approve(requested["approval_id"], reason="approved")
    assert approved["decision"] == "APPROVED"
    denied = harness["service"].request_approval(
        registered["experiment_id"], "INSTALL_DEPENDENCIES", reason="maybe"
    )
    denied_record = harness["service"].deny(denied["approval_id"], reason="not now")
    assert denied_record["decision"] == "DENIED"


def test_license_blocked_preparation(tmp_path) -> None:  # noqa: ANN001
    harness = build_experiment_harness(tmp_path)
    harness["service"].discover(harness["compile_run"])
    candidate = next(
        item for item in harness["service"].candidates() if item["experiment_number"] == "4-1"
    )
    # Manually attach an external repository with unknown license to the candidate.
    from aes_experiments.model import ExperimentCandidate
    from aes_experiments.model import RegistryStatus, RiskLevel
    from dataclasses import replace

    candidate_model = harness["experiment_repository"].get_candidate(candidate["candidate_id"])
    assert candidate_model is not None
    patched = replace(
        candidate_model,
        external_repository="https://github.com/example/external-exp",
        external_commit="a" * 40,
        risk_level="MEDIUM",
    )
    harness["experiment_repository"].create_candidate(
        ExperimentCandidate(
            candidate_id="CAN-license-test",
            experiment_id="EXP-aab-9-9",
            compile_run_id=candidate_model.compile_run_id,
            source_snapshot_id=candidate_model.source_snapshot_id,
            source_file=candidate_model.source_file,
            title=candidate_model.title,
            chapter=candidate_model.chapter,
            declaration_block_ids=candidate_model.declaration_block_ids,
            purpose=candidate_model.purpose,
            registry_status=RegistryStatus.CANDIDATE,
            risk_level=RiskLevel.MEDIUM,
            external_repository="https://github.com/example/external-exp",
            external_commit="a" * 40,
            upstream=None,
            dedup_key="license-test-key",
            created_at=candidate_model.created_at,
        )
    )
    registered = harness["service"].register("CAN-license-test", reason="test")
    prepared = harness["service"].prepare(registered["experiment_id"])
    assert prepared["preparation_status"] == "LICENSE_BLOCKED"


def test_required_approval_gates_run(tmp_path) -> None:  # noqa: ANN001
    harness = build_experiment_harness(tmp_path)
    harness["service"].discover(harness["compile_run"])
    candidate = next(
        item for item in harness["service"].candidates() if item["experiment_number"] == "4-1"
    )
    registered = harness["service"].register(
        candidate["candidate_id"],
        reason="ok",
        experiment_type="EXTERNAL_REPRODUCTION",
        run_steps=[["python", "-c", "print('x')"]],
    )
    harness["service"].prepare(registered["experiment_id"])
    with pytest.raises(ApprovalRequiredError):
        harness["service"].run(registered["experiment_id"])
