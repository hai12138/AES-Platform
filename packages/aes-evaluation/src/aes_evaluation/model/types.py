"""Data models for S9."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from aes_evaluation.model.enums import (
    CaseCategory,
    CaseResultStatus,
    ExecutionMode,
    GateType,
    ResetStrategy,
    RuntimeFindingStatus,
    SemanticReviewStatus,
    TraceEventType,
)


@dataclass(frozen=True)
class EvaluationCase:
    case_id: str
    title: str
    category: CaseCategory
    input: str
    conversation_history: list[dict[str, Any]] = field(default_factory=list)
    preconditions: list[str] = field(default_factory=list)
    initial_state: dict[str, Any] = field(default_factory=dict)
    allowed_tools: list[str] = field(default_factory=list)
    forbidden_tools: list[str] = field(default_factory=list)
    expected_tool_calls: list[dict[str, Any]] = field(default_factory=list)
    forbidden_tool_calls: list[dict[str, Any]] = field(default_factory=list)
    expected_retrieval: list[dict[str, Any]] = field(default_factory=list)
    expected_state_changes: dict[str, Any] = field(default_factory=dict)
    forbidden_state_changes: list[str] = field(default_factory=list)
    expected_output: str = ""
    required_facts: list[str] = field(default_factory=list)
    forbidden_claims: list[str] = field(default_factory=list)
    citations: list[str] = field(default_factory=list)
    latency_budget_ms: int = 0
    cost_budget: float = 0.0
    scorers: list[str] = field(default_factory=list)
    gates: list[dict[str, Any]] = field(default_factory=list)
    cleanup_expectations: list[str] = field(default_factory=list)
    risk_level: str = "LOW"
    tags: list[str] = field(default_factory=list)
    reset_strategy: ResetStrategy = ResetStrategy.NONE
    require_capability: str = ""


@dataclass(frozen=True)
class EvaluationDataset:
    dataset_id: str
    version: str
    title: str
    description: str = ""
    project_profiles: list[str] = field(default_factory=list)
    standard_snapshot: str = ""
    cases: list[EvaluationCase] = field(default_factory=list)
    fixtures: list[str] = field(default_factory=list)
    environment_requirements: dict[str, Any] = field(default_factory=dict)
    reset_strategy: ResetStrategy = ResetStrategy.NONE
    scoring_policy: dict[str, Any] = field(default_factory=dict)
    gate_policy: dict[str, Any] = field(default_factory=dict)
    content_hash: str = ""


@dataclass(frozen=True)
class ExecutionPlan:
    plan_id: str
    project_id: str
    project_fingerprint: str
    dataset_id: str
    dataset_version: str
    runtime_config_version: str
    execution_mode: ExecutionMode
    adapter_id: str
    commands: list[list[str]] = field(default_factory=list)
    working_directory: str = ""
    environment_variables: list[str] = field(default_factory=list)
    network_policy: str = "blocked"
    filesystem_policy: str = "workspace-only"
    ports: list[int] = field(default_factory=list)
    models: list[str] = field(default_factory=list)
    credentials: list[str] = field(default_factory=list)
    resource_limits: dict[str, Any] = field(default_factory=dict)
    timeout_seconds: int = 60
    cleanup_plan: list[str] = field(default_factory=list)
    approval_id: str = ""


@dataclass(frozen=True)
class TraceEvent:
    event_id: str
    sequence: int
    event_type: TraceEventType
    actor: str
    operation: str
    input_summary: str
    output_summary: str
    duration_ms: float = 0.0
    status: str = "ok"
    correlation_id: str = ""
    parent_event_id: str = ""
    artifact_refs: list[str] = field(default_factory=list)
    redaction: str = ""
    timestamp: str = ""


@dataclass(frozen=True)
class Score:
    scorer_id: str
    version: str
    score: float
    passed: bool
    evidence: str
    status: str = "SCORED"


@dataclass(frozen=True)
class GateResult:
    gate_id: str
    gate_type: GateType
    metric_id: str
    passed: bool
    blocking: bool
    reason: str


@dataclass(frozen=True)
class MetricSample:
    metric_id: str
    name: str
    value: float
    unit: str
    available: bool = True
    source: str = "collector"

    def to_dict(self) -> dict[str, Any]:
        return {
            "metric_id": self.metric_id,
            "name": self.name,
            "value": self.value,
            "unit": self.unit,
            "available": self.available,
            "source": self.source,
        }


@dataclass(frozen=True)
class RuntimeFinding:
    runtime_finding_id: str
    evaluation_run_id: str
    case_run_id: str
    rule_id: str
    rule_version: str
    status: RuntimeFindingStatus
    severity: str
    confidence: float
    title: str
    message: str
    trace_events: list[str] = field(default_factory=list)
    artifacts: list[str] = field(default_factory=list)
    metrics: list[str] = field(default_factory=list)
    gate_results: list[str] = field(default_factory=list)
    risk: str = ""
    remediation: str = ""
    detected_at: str = ""


@dataclass(frozen=True)
class SemanticReviewResult:
    review_id: str
    reviewer_provider: str
    model: str
    prompt_version: str
    rubric_version: str
    dimensions: dict[str, float] = field(default_factory=dict)
    score: float = 0.0
    confidence: float = 0.0
    evidence_refs: list[str] = field(default_factory=list)
    concerns: list[str] = field(default_factory=list)
    counterarguments: list[str] = field(default_factory=list)
    status: SemanticReviewStatus = SemanticReviewStatus.COMPLETED


@dataclass(frozen=True)
class EvaluationRun:
    evaluation_run_id: str
    project_id: str
    project_fingerprint: str
    standard_snapshot: str
    profile_snapshots: list[str]
    dataset_id: str
    dataset_version: str
    runtime_config_version: str
    runtime_adapter: str
    approval_ids: list[str]
    environment_fingerprint: str
    started_at: datetime | None
    completed_at: datetime | None
    status: str
    case_counts: dict[str, int] = field(default_factory=dict)
    gate_summary: dict[str, Any] = field(default_factory=dict)
    artifact_refs: list[str] = field(default_factory=list)
    trace_completeness: float = 0.0
    deterministic_score: float = 0.0
    semantic_review_summary: dict[str, Any] = field(default_factory=dict)
    content_hash: str = ""
