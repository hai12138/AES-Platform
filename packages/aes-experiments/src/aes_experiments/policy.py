"""Experiment type policies, risk and reproducibility defaults (S5)."""

from __future__ import annotations

from dataclasses import dataclass, field

from aes_experiments.model.enums import (
    ApprovalOperation,
    ExperimentType,
    NetworkPolicy,
    RiskLevel,
    RunnerExecutionMode,
)


@dataclass(frozen=True)
class ExperimentPolicy:
    experiment_type: ExperimentType
    default_execution_mode: RunnerExecutionMode
    network_policy: NetworkPolicy
    allows_model: bool
    requires_external_service: bool
    requires_manual_approval: bool
    reproducibility_level: int          # 1 (registration) .. 5 (bit-reproducible)
    default_risk: RiskLevel
    required_approvals: tuple[ApprovalOperation, ...] = field(default_factory=tuple)
    default_timeout: float = 120.0
    default_resource_limits: dict[str, float] = field(default_factory=dict)


# Default policies per frozen experiment type.  High-risk types default to
# NONE (registration only) unless explicit user approval is granted.
DEFAULT_POLICIES: dict[ExperimentType, ExperimentPolicy] = {
    ExperimentType.READING_ONLY: ExperimentPolicy(
        experiment_type=ExperimentType.READING_ONLY,
        default_execution_mode=RunnerExecutionMode.NONE,
        network_policy=NetworkPolicy.OFF,
        allows_model=False,
        requires_external_service=False,
        requires_manual_approval=False,
        reproducibility_level=1,
        default_risk=RiskLevel.LOW,
    ),
    ExperimentType.STATIC_ANALYSIS: ExperimentPolicy(
        experiment_type=ExperimentType.STATIC_ANALYSIS,
        default_execution_mode=RunnerExecutionMode.SUBPROCESS,
        network_policy=NetworkPolicy.OFF,
        allows_model=False,
        requires_external_service=False,
        requires_manual_approval=False,
        reproducibility_level=4,
        default_risk=RiskLevel.LOW,
    ),
    ExperimentType.DETERMINISTIC_UNIT: ExperimentPolicy(
        experiment_type=ExperimentType.DETERMINISTIC_UNIT,
        default_execution_mode=RunnerExecutionMode.SUBPROCESS,
        network_policy=NetworkPolicy.OFF,
        allows_model=False,
        requires_external_service=False,
        requires_manual_approval=False,
        reproducibility_level=5,
        default_risk=RiskLevel.LOW,
        default_timeout=300.0,
    ),
    ExperimentType.DETERMINISTIC_INTEGRATION: ExperimentPolicy(
        experiment_type=ExperimentType.DETERMINISTIC_INTEGRATION,
        default_execution_mode=RunnerExecutionMode.SUBPROCESS,
        network_policy=NetworkPolicy.OFF,
        allows_model=False,
        requires_external_service=False,
        requires_manual_approval=True,
        reproducibility_level=4,
        default_risk=RiskLevel.MEDIUM,
        required_approvals=(ApprovalOperation.INSTALL_DEPENDENCIES,),
        default_timeout=600.0,
    ),
    ExperimentType.MODEL_ASSISTED: ExperimentPolicy(
        experiment_type=ExperimentType.MODEL_ASSISTED,
        default_execution_mode=RunnerExecutionMode.SUBPROCESS,
        network_policy=NetworkPolicy.OFF,
        allows_model=True,
        requires_external_service=False,
        requires_manual_approval=True,
        reproducibility_level=2,
        default_risk=RiskLevel.MEDIUM,
        required_approvals=(ApprovalOperation.REMOTE_MODEL_API,),
        default_timeout=600.0,
    ),
    ExperimentType.TOOL_INTERACTION: ExperimentPolicy(
        experiment_type=ExperimentType.TOOL_INTERACTION,
        default_execution_mode=RunnerExecutionMode.SUBPROCESS,
        network_policy=NetworkPolicy.OFF,
        allows_model=False,
        requires_external_service=True,
        requires_manual_approval=True,
        reproducibility_level=3,
        default_risk=RiskLevel.MEDIUM,
        required_approvals=(ApprovalOperation.ENABLE_NETWORK,),
        default_timeout=600.0,
    ),
    ExperimentType.RAG_EVALUATION: ExperimentPolicy(
        experiment_type=ExperimentType.RAG_EVALUATION,
        default_execution_mode=RunnerExecutionMode.SUBPROCESS,
        network_policy=NetworkPolicy.OFF,
        allows_model=True,
        requires_external_service=False,
        requires_manual_approval=True,
        reproducibility_level=3,
        default_risk=RiskLevel.MEDIUM,
        required_approvals=(ApprovalOperation.REMOTE_MODEL_API, ApprovalOperation.INSTALL_DEPENDENCIES),
        default_timeout=900.0,
    ),
    ExperimentType.AGENT_TRAJECTORY: ExperimentPolicy(
        experiment_type=ExperimentType.AGENT_TRAJECTORY,
        default_execution_mode=RunnerExecutionMode.NONE,
        network_policy=NetworkPolicy.OFF,
        allows_model=True,
        requires_external_service=True,
        requires_manual_approval=True,
        reproducibility_level=2,
        default_risk=RiskLevel.HIGH,
        required_approvals=(
            ApprovalOperation.RUN_HIGH_RISK,
            ApprovalOperation.ENABLE_NETWORK,
            ApprovalOperation.REMOTE_MODEL_API,
        ),
        default_timeout=1800.0,
    ),
    ExperimentType.MULTI_AGENT: ExperimentPolicy(
        experiment_type=ExperimentType.MULTI_AGENT,
        default_execution_mode=RunnerExecutionMode.NONE,
        network_policy=NetworkPolicy.OFF,
        allows_model=True,
        requires_external_service=True,
        requires_manual_approval=True,
        reproducibility_level=2,
        default_risk=RiskLevel.HIGH,
        required_approvals=(
            ApprovalOperation.RUN_HIGH_RISK,
            ApprovalOperation.ENABLE_NETWORK,
            ApprovalOperation.REMOTE_MODEL_API,
        ),
        default_timeout=3600.0,
    ),
    ExperimentType.REALTIME_MULTIMODAL: ExperimentPolicy(
        experiment_type=ExperimentType.REALTIME_MULTIMODAL,
        default_execution_mode=RunnerExecutionMode.NONE,
        network_policy=NetworkPolicy.OFF,
        allows_model=True,
        requires_external_service=True,
        requires_manual_approval=True,
        reproducibility_level=1,
        default_risk=RiskLevel.HIGH,
        required_approvals=(
            ApprovalOperation.RUN_HIGH_RISK,
            ApprovalOperation.ENABLE_NETWORK,
            ApprovalOperation.REMOTE_MODEL_API,
        ),
        default_timeout=3600.0,
    ),
    ExperimentType.EXTERNAL_REPRODUCTION: ExperimentPolicy(
        experiment_type=ExperimentType.EXTERNAL_REPRODUCTION,
        default_execution_mode=RunnerExecutionMode.SUBPROCESS,
        network_policy=NetworkPolicy.OFF,
        allows_model=False,
        requires_external_service=False,
        requires_manual_approval=True,
        reproducibility_level=3,
        default_risk=RiskLevel.MEDIUM,
        required_approvals=(
            ApprovalOperation.CLONE_EXTERNAL,
            ApprovalOperation.INSTALL_DEPENDENCIES,
        ),
        default_timeout=1800.0,
    ),
    ExperimentType.HARDWARE_DEPENDENT: ExperimentPolicy(
        experiment_type=ExperimentType.HARDWARE_DEPENDENT,
        default_execution_mode=RunnerExecutionMode.NONE,
        network_policy=NetworkPolicy.OFF,
        allows_model=False,
        requires_external_service=False,
        requires_manual_approval=True,
        reproducibility_level=1,
        default_risk=RiskLevel.HIGH,
        required_approvals=(ApprovalOperation.ACCESS_GPU,),
        default_timeout=3600.0,
    ),
}


def policy_for(experiment_type: ExperimentType) -> ExperimentPolicy:
    return DEFAULT_POLICIES[experiment_type]


def risk_for_manifest(experiment_type: ExperimentType, *, has_external_repo: bool = False) -> RiskLevel:
    base = policy_for(experiment_type).default_risk
    if has_external_repo and base.value < RiskLevel.MEDIUM.value:
        return RiskLevel.MEDIUM
    return base


def reproducibility_label(level: int) -> str:
    labels = {
        1: "REGISTRATION_ONLY",
        2: "STRUCTURED_OUTPUT",
        3: "DETERMINISTIC_PROTOCOL",
        4: "LOCKED_DEPENDENCIES",
        5: "BIT_REPRODUCIBLE",
    }
    return labels.get(level, "UNKNOWN")
