"""Unit tests: per-type experiment policies."""

from __future__ import annotations

from aes_experiments.model import ExperimentType, NetworkPolicy, RunnerExecutionMode
from aes_experiments.policy import policy_for, reproducibility_label, risk_for_manifest


def test_reading_only_defaults_to_no_execution() -> None:
    policy = policy_for(ExperimentType.READING_ONLY)
    assert policy.default_execution_mode is RunnerExecutionMode.NONE
    assert policy.network_policy is NetworkPolicy.OFF
    assert policy.default_risk.value == "LOW"


def test_external_reproduction_requires_clone_approval() -> None:
    policy = policy_for(ExperimentType.EXTERNAL_REPRODUCTION)
    operations = {op.value for op in policy.required_approvals}
    assert "CLONE_EXTERNAL" in operations
    assert "INSTALL_DEPENDENCIES" in operations


def test_high_risk_types_require_approval() -> None:
    for experiment_type in (
        ExperimentType.AGENT_TRAJECTORY,
        ExperimentType.MULTI_AGENT,
        ExperimentType.HARDWARE_DEPENDENT,
    ):
        policy = policy_for(experiment_type)
        assert policy.requires_manual_approval is True
        assert policy.default_risk.value in ("HIGH", "CRITICAL")


def test_risk_escalation_with_external_repo() -> None:
    assert risk_for_manifest(ExperimentType.STATIC_ANALYSIS, has_external_repo=True).value == "MEDIUM"
    assert risk_for_manifest(ExperimentType.STATIC_ANALYSIS, has_external_repo=False).value == "LOW"


def test_reproducibility_labels() -> None:
    assert reproducibility_label(5) == "BIT_REPRODUCIBLE"
    assert reproducibility_label(1) == "REGISTRATION_ONLY"
