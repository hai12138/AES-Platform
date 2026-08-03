"""S12 value objects."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any


def _utcnow() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def content_hash(payload: dict[str, Any]) -> str:
    canonical = json.dumps(payload, sort_keys=True, ensure_ascii=False, default=str)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


@dataclass
class ProjectIntent:
    intent_id: str
    version: str
    project_id: str
    project_type: str
    title: str
    business_goal: str
    primary_users: list[str] = field(default_factory=list)
    primary_scenarios: list[str] = field(default_factory=list)
    out_of_scope: list[str] = field(default_factory=list)
    success_criteria: list[str] = field(default_factory=list)
    quality_attributes: list[str] = field(default_factory=list)
    risk_tolerance: str = "LOW"
    data_sensitivity: str = "PUBLIC"
    deployment_target: str = ""
    supported_interfaces: list[str] = field(default_factory=list)
    expected_scale: str = ""
    latency_expectations: str = ""
    cost_expectations: str = ""
    model_constraints: list[str] = field(default_factory=list)
    tool_constraints: list[str] = field(default_factory=list)
    integration_constraints: list[str] = field(default_factory=list)
    compliance_constraints: list[str] = field(default_factory=list)
    preferred_languages: list[str] = field(default_factory=list)
    preferred_frameworks: list[str] = field(default_factory=list)
    existing_assets: list[str] = field(default_factory=list)
    explicit_decisions: dict[str, str] = field(default_factory=dict)
    open_questions: list[str] = field(default_factory=list)
    created_at: str = field(default_factory=_utcnow)
    content_hash: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "intent_id": self.intent_id,
            "version": self.version,
            "project_id": self.project_id,
            "project_type": self.project_type,
            "title": self.title,
            "business_goal": self.business_goal,
            "primary_users": self.primary_users,
            "primary_scenarios": self.primary_scenarios,
            "out_of_scope": self.out_of_scope,
            "success_criteria": self.success_criteria,
            "quality_attributes": self.quality_attributes,
            "risk_tolerance": self.risk_tolerance,
            "data_sensitivity": self.data_sensitivity,
            "deployment_target": self.deployment_target,
            "supported_interfaces": self.supported_interfaces,
            "expected_scale": self.expected_scale,
            "latency_expectations": self.latency_expectations,
            "cost_expectations": self.cost_expectations,
            "model_constraints": self.model_constraints,
            "tool_constraints": self.tool_constraints,
            "integration_constraints": self.integration_constraints,
            "compliance_constraints": self.compliance_constraints,
            "preferred_languages": self.preferred_languages,
            "preferred_frameworks": self.preferred_frameworks,
            "existing_assets": self.existing_assets,
            "explicit_decisions": self.explicit_decisions,
            "open_questions": self.open_questions,
            "created_at": self.created_at,
            "content_hash": self.content_hash or content_hash(self._hashable()),
        }

    def _hashable(self) -> dict[str, Any]:
        return {key: value for key, value in self.__dict__.items() if key != "content_hash"}


@dataclass(frozen=True)
class RequirementDecision:
    dimension: str
    decision: str
    rationale: str = ""
    source: str = "user"

    def to_dict(self) -> dict[str, Any]:
        return {
            "dimension": self.dimension,
            "decision": self.decision,
            "rationale": self.rationale,
            "source": self.source,
        }


@dataclass
class ArchitectureDecision:
    decision_id: str
    project_id: str
    title: str
    status: str
    context: str = ""
    decision: str = ""
    alternatives: list[str] = field(default_factory=list)
    rationale: str = ""
    tradeoffs: list[str] = field(default_factory=list)
    affected_components: list[str] = field(default_factory=list)
    affected_rules: list[str] = field(default_factory=list)
    evidence: list[str] = field(default_factory=list)
    risks: list[str] = field(default_factory=list)
    rollback: str = ""
    review_date: str = ""
    created_at: str = field(default_factory=_utcnow)
    content_hash: str = ""

    def to_dict(self) -> dict[str, Any]:
        data = {
            "decision_id": self.decision_id,
            "project_id": self.project_id,
            "title": self.title,
            "status": self.status,
            "context": self.context,
            "decision": self.decision,
            "alternatives": self.alternatives,
            "rationale": self.rationale,
            "tradeoffs": self.tradeoffs,
            "affected_components": self.affected_components,
            "affected_rules": self.affected_rules,
            "evidence": self.evidence,
            "risks": self.risks,
            "rollback": self.rollback,
            "review_date": self.review_date,
            "created_at": self.created_at,
        }
        data["content_hash"] = self.content_hash or content_hash(data)
        return data


@dataclass
class ProjectBlueprint:
    blueprint_id: str
    version: str
    project_intent: str
    project_type: str
    project_id: str = ""
    selected_profiles: list[str] = field(default_factory=list)
    standard_release: str = ""
    standard_snapshot: str = ""
    architecture_style: str = "simple"
    language: str = "python"
    frameworks: list[str] = field(default_factory=list)
    runtime: str = ""
    interfaces: list[str] = field(default_factory=list)
    components: list[str] = field(default_factory=list)
    data_flows: list[str] = field(default_factory=list)
    agent_topology: str = "single"
    model_providers: list[str] = field(default_factory=list)
    tools: list[str] = field(default_factory=list)
    mcp: bool = False
    rag: bool = False
    memory: bool = False
    state: bool = False
    security: dict[str, Any] = field(default_factory=dict)
    authorization: str = ""
    evaluation: list[str] = field(default_factory=list)
    observability: bool = False
    deployment: str = ""
    ci_cd: str = ""
    testing: list[str] = field(default_factory=list)
    performance_budget: str = ""
    cost_budget: str = ""
    acceptance_gates: list[str] = field(default_factory=list)
    project_structure: list[str] = field(default_factory=list)
    configuration_strategy: str = ""
    dependency_strategy: str = ""
    migration_strategy: str = ""
    open_decisions: list[str] = field(default_factory=list)
    adrs: list[str] = field(default_factory=list)
    assumed_decisions: list[str] = field(default_factory=list)
    exceptions: list[str] = field(default_factory=list)
    evaluation_dataset: str = ""
    created_at: str = field(default_factory=_utcnow)
    status: str = "DRAFT"
    content_hash: str = ""

    def to_dict(self) -> dict[str, Any]:
        data = {
            "blueprint_id": self.blueprint_id,
            "version": self.version,
            "project_intent": self.project_intent,
            "project_id": self.project_id,
            "project_type": self.project_type,
            "selected_profiles": self.selected_profiles,
            "standard_release": self.standard_release,
            "standard_snapshot": self.standard_snapshot,
            "architecture_style": self.architecture_style,
            "language": self.language,
            "frameworks": self.frameworks,
            "runtime": self.runtime,
            "interfaces": self.interfaces,
            "components": self.components,
            "data_flows": self.data_flows,
            "agent_topology": self.agent_topology,
            "model_providers": self.model_providers,
            "tools": self.tools,
            "mcp": self.mcp,
            "rag": self.rag,
            "memory": self.memory,
            "state": self.state,
            "security": self.security,
            "authorization": self.authorization,
            "evaluation": self.evaluation,
            "observability": self.observability,
            "deployment": self.deployment,
            "ci_cd": self.ci_cd,
            "testing": self.testing,
            "performance_budget": self.performance_budget,
            "cost_budget": self.cost_budget,
            "acceptance_gates": self.acceptance_gates,
            "project_structure": self.project_structure,
            "configuration_strategy": self.configuration_strategy,
            "dependency_strategy": self.dependency_strategy,
            "migration_strategy": self.migration_strategy,
            "open_decisions": self.open_decisions,
            "adrs": self.adrs,
            "assumed_decisions": self.assumed_decisions,
            "exceptions": self.exceptions,
            "evaluation_dataset": self.evaluation_dataset,
            "created_at": self.created_at,
            "status": self.status,
        }
        hashable = {key: value for key, value in data.items() if key not in ("created_at", "status", "content_hash")}
        data["content_hash"] = self.content_hash or content_hash(hashable)
        return data


@dataclass
class ProjectBaseline:
    baseline_id: str
    project_id: str
    project_path: str
    project_type: str
    git_clean: bool = True
    git_commit: str = ""
    project_fingerprint: str = ""
    environment_fingerprint: str = ""
    standard_snapshot: str = ""
    profiles: list[str] = field(default_factory=list)
    audit_id: str = ""
    evaluation_run_id: str = ""
    test_commands: list[str] = field(default_factory=list)
    known_failures: list[str] = field(default_factory=list)
    dirty_files: list[str] = field(default_factory=list)
    is_git: bool = True
    snapshot_baseline: dict[str, str] = field(default_factory=dict)
    runtime_blocked: bool = False
    created_at: str = field(default_factory=_utcnow)
    immutable: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "baseline_id": self.baseline_id,
            "project_id": self.project_id,
            "project_path": self.project_path,
            "project_type": self.project_type,
            "git_clean": self.git_clean,
            "git_commit": self.git_commit,
            "project_fingerprint": self.project_fingerprint,
            "environment_fingerprint": self.environment_fingerprint,
            "standard_snapshot": self.standard_snapshot,
            "profiles": self.profiles,
            "audit_id": self.audit_id,
            "evaluation_run_id": self.evaluation_run_id,
            "test_commands": self.test_commands,
            "known_failures": self.known_failures,
            "dirty_files": self.dirty_files,
            "is_git": self.is_git,
            "snapshot_baseline": self.snapshot_baseline,
            "runtime_blocked": self.runtime_blocked,
            "created_at": self.created_at,
        }


@dataclass
class Gap:
    gap_id: str
    project_id: str
    baseline_id: str
    rule_id: str
    rule_version: str = ""
    profile_ids: list[str] = field(default_factory=list)
    source: str = "static"
    finding_ids: list[str] = field(default_factory=list)
    runtime_finding_ids: list[str] = field(default_factory=list)
    status: str = "CONFIRMED"
    severity: str = "LOW"
    confidence: str = "MEDIUM"
    description: str = ""
    current_evidence: str = ""
    expected_state: str = ""
    risk: str = ""
    dependencies: list[str] = field(default_factory=list)
    affected_files: list[str] = field(default_factory=list)
    affected_components: list[str] = field(default_factory=list)
    recommended_actions: list[str] = field(default_factory=list)
    verification_requirements: list[str] = field(default_factory=list)
    estimated_complexity: str = "LOW"
    breaking_risk: str = "LOW"
    migration_priority: int = 10
    review_status: str = "PENDING"

    def to_dict(self) -> dict[str, Any]:
        return {
            "gap_id": self.gap_id,
            "project_id": self.project_id,
            "baseline_id": self.baseline_id,
            "rule_id": self.rule_id,
            "rule_version": self.rule_version,
            "profile_ids": self.profile_ids,
            "source": self.source,
            "finding_ids": self.finding_ids,
            "runtime_finding_ids": self.runtime_finding_ids,
            "status": self.status,
            "severity": self.severity,
            "confidence": self.confidence,
            "description": self.description,
            "current_evidence": self.current_evidence,
            "expected_state": self.expected_state,
            "risk": self.risk,
            "dependencies": self.dependencies,
            "affected_files": self.affected_files,
            "affected_components": self.affected_components,
            "recommended_actions": self.recommended_actions,
            "verification_requirements": self.verification_requirements,
            "estimated_complexity": self.estimated_complexity,
            "breaking_risk": self.breaking_risk,
            "migration_priority": self.migration_priority,
            "review_status": self.review_status,
        }


@dataclass
class MigrationPlan:
    migration_plan_id: str
    version: str
    project_id: str
    baseline_id: str
    target_standard: str = ""
    target_profiles: list[str] = field(default_factory=list)
    target_blueprint: str = ""
    strategy: str = "IN_PLACE_INCREMENTAL"
    stages: list[dict[str, Any]] = field(default_factory=list)
    dependencies: dict[str, list[str]] = field(default_factory=dict)
    risks: list[str] = field(default_factory=list)
    breaking_changes: list[str] = field(default_factory=list)
    required_approvals: list[str] = field(default_factory=list)
    required_capabilities: list[str] = field(default_factory=list)
    test_strategy: str = ""
    evaluation_strategy: str = ""
    rollback_strategy: str = "FILE_TRANSACTION_ROLLBACK"
    estimated_scope: str = ""
    blocked_items: list[str] = field(default_factory=list)
    review_required_items: list[str] = field(default_factory=list)
    created_at: str = field(default_factory=_utcnow)
    status: str = "DRAFT"
    immutable: bool = False
    content_hash: str = ""

    def to_dict(self) -> dict[str, Any]:
        data = {
            "migration_plan_id": self.migration_plan_id,
            "version": self.version,
            "project_id": self.project_id,
            "baseline_id": self.baseline_id,
            "target_standard": self.target_standard,
            "target_profiles": self.target_profiles,
            "target_blueprint": self.target_blueprint,
            "strategy": self.strategy,
            "stages": self.stages,
            "dependencies": self.dependencies,
            "risks": self.risks,
            "breaking_changes": self.breaking_changes,
            "required_approvals": self.required_approvals,
            "required_capabilities": self.required_capabilities,
            "test_strategy": self.test_strategy,
            "evaluation_strategy": self.evaluation_strategy,
            "rollback_strategy": self.rollback_strategy,
            "estimated_scope": self.estimated_scope,
            "blocked_items": self.blocked_items,
            "review_required_items": self.review_required_items,
            "created_at": self.created_at,
            "status": self.status,
        }
        hashable = {key: value for key, value in data.items() if key not in ("created_at", "status", "content_hash")}
        data["content_hash"] = self.content_hash or content_hash(hashable)
        return data


@dataclass
class MigrationStage:
    stage_id: str
    migration_plan_id: str
    sequence: int
    title: str
    purpose: str = ""
    status: str = "PLANNED"
    gap_ids: list[str] = field(default_factory=list)
    scope: str = ""
    allowed_paths: list[str] = field(default_factory=list)
    forbidden_paths: list[str] = field(default_factory=list)
    expected_changes: list[dict[str, Any]] = field(default_factory=list)
    change_method: str = "TEMPLATE"
    required_capabilities: list[str] = field(default_factory=list)
    required_approvals: list[str] = field(default_factory=list)
    preconditions: list[str] = field(default_factory=list)
    commands: list[list[str]] = field(default_factory=list)
    tests: list[str] = field(default_factory=list)
    static_audit_scope: str = ""
    runtime_evaluation_scope: str = ""
    completion_gates: list[str] = field(default_factory=list)
    rollback: str = "FILE_TRANSACTION_ROLLBACK"
    dependencies: list[str] = field(default_factory=list)
    estimated_risk: str = "LOW"

    def to_dict(self) -> dict[str, Any]:
        return {
            "stage_id": self.stage_id,
            "migration_plan_id": self.migration_plan_id,
            "sequence": self.sequence,
            "title": self.title,
            "purpose": self.purpose,
            "status": self.status,
            "gap_ids": self.gap_ids,
            "scope": self.scope,
            "allowed_paths": self.allowed_paths,
            "forbidden_paths": self.forbidden_paths,
            "expected_changes": self.expected_changes,
            "change_method": self.change_method,
            "required_capabilities": self.required_capabilities,
            "required_approvals": self.required_approvals,
            "preconditions": self.preconditions,
            "commands": self.commands,
            "tests": self.tests,
            "static_audit_scope": self.static_audit_scope,
            "runtime_evaluation_scope": self.runtime_evaluation_scope,
            "completion_gates": self.completion_gates,
            "rollback": self.rollback,
            "dependencies": self.dependencies,
            "estimated_risk": self.estimated_risk,
        }


@dataclass
class Change:
    change_id: str
    change_type: str
    path: str
    before_hash: str = ""
    after_hash: str = ""
    reason: str = ""
    rule_ids: list[str] = field(default_factory=list)
    gap_ids: list[str] = field(default_factory=list)
    generator: str = ""
    generator_version: str = ""
    review_status: str = "PENDING"
    content: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "change_id": self.change_id,
            "change_type": self.change_type,
            "path": self.path,
            "before_hash": self.before_hash,
            "after_hash": self.after_hash,
            "reason": self.reason,
            "rule_ids": self.rule_ids,
            "gap_ids": self.gap_ids,
            "generator": self.generator,
            "generator_version": self.generator_version,
            "review_status": self.review_status,
        }


@dataclass
class ChangeSet:
    change_set_id: str
    stage_id: str
    project_fingerprint: str
    base_commit: str = ""
    worktree_id: str = ""
    changes: list[Change] = field(default_factory=list)
    commands: list[list[str]] = field(default_factory=list)
    rollback_artifacts: list[str] = field(default_factory=list)
    content_hash: str = ""

    def to_dict(self) -> dict[str, Any]:
        data = {
            "change_set_id": self.change_set_id,
            "stage_id": self.stage_id,
            "project_fingerprint": self.project_fingerprint,
            "base_commit": self.base_commit,
            "worktree_id": self.worktree_id,
            "changes": [c.to_dict() for c in self.changes],
            "commands": self.commands,
            "rollback_artifacts": self.rollback_artifacts,
        }
        data["content_hash"] = self.content_hash or content_hash(data)
        return data


@dataclass
class TestPlan:
    test_plan_id: str
    stage_id: str
    commands: list[list[str]] = field(default_factory=list)
    unit_tests: list[str] = field(default_factory=list)
    integration_tests: list[str] = field(default_factory=list)
    contract_tests: list[str] = field(default_factory=list)
    security_tests: list[str] = field(default_factory=list)
    evaluation_cases: list[str] = field(default_factory=list)
    performance_checks: list[str] = field(default_factory=list)
    manual_checks: list[str] = field(default_factory=list)
    expected_results: dict[str, str] = field(default_factory=dict)
    known_failures: list[str] = field(default_factory=list)
    timeout: int = 300
    environment: str = "fixture"

    def to_dict(self) -> dict[str, Any]:
        return {
            "test_plan_id": self.test_plan_id,
            "stage_id": self.stage_id,
            "commands": self.commands,
            "unit_tests": self.unit_tests,
            "integration_tests": self.integration_tests,
            "contract_tests": self.contract_tests,
            "security_tests": self.security_tests,
            "evaluation_cases": self.evaluation_cases,
            "performance_checks": self.performance_checks,
            "manual_checks": self.manual_checks,
            "expected_results": self.expected_results,
            "known_failures": self.known_failures,
            "timeout": self.timeout,
            "environment": self.environment,
        }


@dataclass
class ExperienceCandidate:
    candidate_id: str
    project_id: str
    title: str
    description: str
    evidence_level: str = "E3"
    source_refs: list[str] = field(default_factory=list)
    scope_limits: str = ""
    status: str = "REVIEW_QUEUED"
    dedup_key: str = ""
    created_at: str = field(default_factory=_utcnow)

    def to_dict(self) -> dict[str, Any]:
        return {
            "candidate_id": self.candidate_id,
            "project_id": self.project_id,
            "title": self.title,
            "description": self.description,
            "evidence_level": self.evidence_level,
            "source_refs": self.source_refs,
            "scope_limits": self.scope_limits,
            "status": self.status,
            "dedup_key": self.dedup_key,
            "created_at": self.created_at,
        }
