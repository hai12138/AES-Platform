"""Typed domain objects for the experiment domain (S5)."""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass, field
from datetime import datetime
from typing import Any

from aes_experiments.model.enums import (
    ApprovalDecision,
    ApprovalOperation,
    ArtifactType,
    ExperimentType,
    GateType,
    NetworkPolicy,
    PreparationStatus,
    RegistryStatus,
    ResultStatus,
    RiskLevel,
    RunStatus,
    RunnerExecutionMode,
    UpstreamImportKind,
    UpstreamStatus,
)


def sha256_hex(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def canonical_json(data: dict[str, Any]) -> str:
    return json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(",", ":"), default=str)


def _iso(value: datetime | None) -> str | None:
    return value.isoformat() if value is not None else None


def _dt(value: str | datetime | None) -> datetime | None:
    if value is None or isinstance(value, datetime):
        return value
    return datetime.fromisoformat(str(value).replace("Z", "+00:00"))


@dataclass(frozen=True)
class GateDefinition:
    gate_id: str
    description: str
    gate_type: GateType
    metric_id: str | None = None
    expected: Any = None
    operator: str | None = None   # >= <= > < == != in
    min_value: float | None = None
    max_value: float | None = None
    allowed_values: list[Any] = field(default_factory=list)
    blocking: bool = True
    check: str = ""               # human description of the deterministic check
    custom_check_id: str | None = None

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["gate_type"] = self.gate_type.value
        return data

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "GateDefinition":
        return cls(
            gate_id=str(data["gate_id"]),
            description=str(data.get("description", "")),
            gate_type=GateType(data["gate_type"]),
            metric_id=data.get("metric_id"),
            expected=data.get("expected"),
            operator=data.get("operator"),
            min_value=data.get("min_value"),
            max_value=data.get("max_value"),
            allowed_values=list(data.get("allowed_values") or []),
            blocking=bool(data.get("blocking", True)),
            check=str(data.get("check", "")),
            custom_check_id=data.get("custom_check_id"),
        )


@dataclass(frozen=True)
class ExperimentManifest:
    experiment_id: str
    version: int
    title: str
    description: str
    chapter: str
    source_snapshot_id: str
    source_path: str
    source_blocks: list[str] = field(default_factory=list)
    declaration_ids: list[str] = field(default_factory=list)
    experiment_type: ExperimentType = ExperimentType.READING_ONLY
    purpose: str = ""
    hypotheses: list[str] = field(default_factory=list)
    scope: str = ""
    inputs: list[str] = field(default_factory=list)
    datasets: list[str] = field(default_factory=list)
    fixtures: list[str] = field(default_factory=list)
    environment: dict[str, Any] = field(default_factory=dict)
    runtime: str = ""
    dependencies: list[str] = field(default_factory=list)
    external_services: list[str] = field(default_factory=list)
    models: list[str] = field(default_factory=list)
    hardware: dict[str, Any] = field(default_factory=dict)
    credentials: list[str] = field(default_factory=list)      # references only, never plaintext
    network_policy: NetworkPolicy = NetworkPolicy.OFF
    filesystem_policy: dict[str, Any] = field(default_factory=dict)
    execution_protocol: str = ""
    setup_steps: list[list[str]] = field(default_factory=list)  # argv arrays
    run_steps: list[list[str]] = field(default_factory=list)    # argv arrays
    cleanup_steps: list[list[str]] = field(default_factory=list)  # argv arrays
    metrics: list[str] = field(default_factory=list)
    acceptance_gates: list[GateDefinition] = field(default_factory=list)
    timeout: float = 120.0
    resource_limits: dict[str, Any] = field(default_factory=dict)
    expected_artifacts: list[str] = field(default_factory=list)
    external_repositories: list[dict[str, Any]] = field(default_factory=list)
    licenses: list[dict[str, Any]] = field(default_factory=list)
    risk_level: RiskLevel = RiskLevel.LOW
    approval_policy: list[str] = field(default_factory=list)
    upstream_declared_status: str | None = None
    upstream_status_raw: str | None = None
    upstream_status_source: str | None = None
    aes_status: str = "DISCOVERED"
    registry_status: RegistryStatus = RegistryStatus.DISCOVERED
    preparation_status: PreparationStatus = PreparationStatus.NOT_PREPARED
    latest_result: ResultStatus | None = None
    maintainer: str = "aes"
    content_hash: str = ""
    created_at: datetime | None = None
    updated_at: datetime | None = None

    def hash_payload(self) -> str:
        """Deterministic hash over every field except content_hash and timestamps."""
        data = self.to_dict()
        data.pop("content_hash", None)
        data.pop("created_at", None)
        data.pop("updated_at", None)
        return sha256_hex(canonical_json(data))

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["experiment_type"] = self.experiment_type.value
        data["network_policy"] = self.network_policy.value
        data["risk_level"] = self.risk_level.value
        data["registry_status"] = self.registry_status.value
        data["preparation_status"] = self.preparation_status.value
        data["latest_result"] = self.latest_result.value if self.latest_result else None
        data["acceptance_gates"] = [gate.to_dict() for gate in self.acceptance_gates]
        data["created_at"] = _iso(self.created_at)
        data["updated_at"] = _iso(self.updated_at)
        return data

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "ExperimentManifest":
        return cls(
            experiment_id=str(data["experiment_id"]),
            version=int(data.get("version", 1)),
            title=str(data.get("title", "")),
            description=str(data.get("description", "")),
            chapter=str(data.get("chapter", "")),
            source_snapshot_id=str(data.get("source_snapshot") or data.get("source_snapshot_id", "")),
            source_path=str(data.get("source_path", "")),
            source_blocks=list(data.get("source_blocks") or []),
            declaration_ids=list(data.get("declaration_ids") or []),
            experiment_type=ExperimentType(data.get("experiment_type", "READING_ONLY")),
            purpose=str(data.get("purpose", "")),
            hypotheses=list(data.get("hypotheses") or []),
            scope=str(data.get("scope", "")),
            inputs=list(data.get("inputs") or []),
            datasets=list(data.get("datasets") or []),
            fixtures=list(data.get("fixtures") or []),
            environment=dict(data.get("environment") or {}),
            runtime=str(data.get("runtime", "")),
            dependencies=list(data.get("dependencies") or []),
            external_services=list(data.get("external_services") or []),
            models=list(data.get("models") or []),
            hardware=dict(data.get("hardware") or {}),
            credentials=list(data.get("credentials") or []),
            network_policy=NetworkPolicy(data.get("network_policy", "OFF")),
            filesystem_policy=dict(data.get("filesystem_policy") or {}),
            execution_protocol=str(data.get("execution_protocol", "")),
            setup_steps=[list(x) for x in (data.get("setup_steps") or [])],
            run_steps=[list(x) for x in (data.get("run_steps") or [])],
            cleanup_steps=[list(x) for x in (data.get("cleanup_steps") or [])],
            metrics=list(data.get("metrics") or []),
            acceptance_gates=[
                GateDefinition.from_dict(g) for g in (data.get("acceptance_gates") or [])
            ],
            timeout=float(data.get("timeout", 120.0)),
            resource_limits=dict(data.get("resource_limits") or {}),
            expected_artifacts=list(data.get("expected_artifacts") or []),
            external_repositories=list(data.get("external_repositories") or []),
            licenses=list(data.get("licenses") or []),
            risk_level=RiskLevel(data.get("risk_level", "LOW")),
            approval_policy=list(data.get("approval_policy") or []),
            upstream_declared_status=data.get("upstream_declared_status"),
            upstream_status_raw=data.get("upstream_status_raw"),
            upstream_status_source=data.get("upstream_status_source"),
            aes_status=str(data.get("aes_status", "DISCOVERED")),
            registry_status=RegistryStatus(data.get("registry_status", "DISCOVERED")),
            preparation_status=PreparationStatus(
                data.get("preparation_status", "NOT_PREPARED")
            ),
            latest_result=ResultStatus(data["latest_result"]) if data.get("latest_result") else None,
            maintainer=str(data.get("maintainer", "aes")),
            content_hash=str(data.get("content_hash", "")),
            created_at=_dt(data.get("created_at")),
            updated_at=_dt(data.get("updated_at")),
        )


@dataclass(frozen=True)
class UpstreamStatusRecord:
    experiment_id: str
    upstream_declared_status: str | None
    upstream_status_raw: str
    upstream_status_source: str
    aes_registry_status: RegistryStatus
    aes_preparation_status: PreparationStatus
    aes_latest_result: ResultStatus | None
    import_kind: UpstreamImportKind = UpstreamImportKind.DIRECT
    mapping_rule_id: str | None = None
    confidence: float = 1.0

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["aes_registry_status"] = self.aes_registry_status.value
        data["aes_preparation_status"] = self.aes_preparation_status.value
        data["aes_latest_result"] = self.aes_latest_result.value if self.aes_latest_result else None
        data["import_kind"] = self.import_kind.value
        return data


@dataclass(frozen=True)
class ExperimentCandidate:
    candidate_id: str
    experiment_id: str
    compile_run_id: str
    source_snapshot_id: str
    source_file: str
    title: str
    chapter: str
    experiment_number: str | None = None
    declaration_block_ids: list[str] = field(default_factory=list)
    purpose: str = ""
    steps: list[str] = field(default_factory=list)
    metrics: list[str] = field(default_factory=list)
    gates: list[str] = field(default_factory=list)
    environment_notes: list[str] = field(default_factory=list)
    external_repository: str | None = None
    external_commit: str | None = None
    upstream: UpstreamStatusRecord | None = None
    missing_fields: list[str] = field(default_factory=list)
    registry_status: RegistryStatus = RegistryStatus.CANDIDATE
    risk_level: RiskLevel = RiskLevel.LOW
    dedup_key: str = ""
    created_at: datetime | None = None

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["registry_status"] = self.registry_status.value
        data["risk_level"] = self.risk_level.value
        data["upstream"] = self.upstream.to_dict() if self.upstream else None
        data["created_at"] = _iso(self.created_at)
        return data


@dataclass(frozen=True)
class RegisteredExperiment:
    experiment_id: str
    current_version: int
    title: str
    chapter: str
    source_snapshot_id: str
    source_path: str
    experiment_type: ExperimentType
    registry_status: RegistryStatus
    preparation_status: PreparationStatus
    risk_level: RiskLevel
    upstream_declared_status: str | None
    upstream_status_raw: str | None
    latest_result: ResultStatus | None
    content_hash: str
    created_at: datetime
    updated_at: datetime

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["experiment_type"] = self.experiment_type.value
        data["registry_status"] = self.registry_status.value
        data["preparation_status"] = self.preparation_status.value
        data["risk_level"] = self.risk_level.value
        data["latest_result"] = self.latest_result.value if self.latest_result else None
        data["created_at"] = _iso(self.created_at)
        data["updated_at"] = _iso(self.updated_at)
        return data


@dataclass(frozen=True)
class ExperimentVersionRecord:
    experiment_id: str
    version: int
    manifest_hash: str
    supersedes_version: int | None
    created_at: datetime

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["created_at"] = _iso(self.created_at)
        return data


@dataclass(frozen=True)
class ApprovalRecord:
    approval_id: str
    experiment_id: str
    manifest_version: int
    operation: ApprovalOperation
    scope: str
    requested_at: datetime
    decision: ApprovalDecision = ApprovalDecision.PENDING
    approved_at: datetime | None = None
    reason: str = ""
    expires_at: datetime | None = None
    approver: str = "human"

    def is_active(self, now: datetime | None = None) -> bool:
        if self.decision is not ApprovalDecision.APPROVED:
            return False
        if self.expires_at is None:
            return False
        current = now or datetime.now().astimezone().replace(tzinfo=None)
        return current <= self.expires_at

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["operation"] = self.operation.value
        data["decision"] = self.decision.value
        data["requested_at"] = _iso(self.requested_at)
        data["approved_at"] = _iso(self.approved_at)
        data["expires_at"] = _iso(self.expires_at)
        return data


@dataclass(frozen=True)
class EnvironmentFingerprint:
    os: str
    python_version: str
    architecture: str
    package_manager: str | None = None
    lock_file: str | None = None
    dependency_versions: dict[str, str] = field(default_factory=dict)
    model_versions: dict[str, str] = field(default_factory=dict)
    dataset_versions: dict[str, str] = field(default_factory=dict)
    env_var_names: list[str] = field(default_factory=list)
    gpu: str | None = None
    cpu: str | None = None
    locale: str | None = None
    timezone: str | None = None
    random_seed: int | None = None
    git_commit: str | None = None
    runner_version: str | None = None
    harness_version: str | None = None
    fingerprint_hash: str = ""

    def compute_hash(self) -> str:
        data = asdict(self)
        data.pop("fingerprint_hash", None)
        return sha256_hex(canonical_json(data))

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class ArtifactRecord:
    artifact_id: str
    run_id: str
    artifact_type: ArtifactType
    filename: str
    mime: str
    size: int
    sha256: str
    generated_at: datetime
    producer: str
    sensitive: bool = False
    retention: str = "stage"
    local_path: str = ""
    complete: bool = True

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["artifact_type"] = self.artifact_type.value
        data["generated_at"] = _iso(self.generated_at)
        return data


@dataclass(frozen=True)
class MetricResult:
    metric_id: str
    name: str
    value: Any = None
    unit: str | None = None
    aggregation: str = "scalar"
    source: str = "runner"
    collector: str = "process"
    validity: str = "valid"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class GateResult:
    gate_id: str
    metric_id: str | None
    operator: str | None
    expected: Any
    actual: Any
    passed: bool
    blocking: bool
    reason: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class ExperimentRun:
    run_id: str
    experiment_id: str
    manifest_version: int
    source_snapshot_id: str
    source_commit: str | None
    runner_id: str
    runner_version: str
    harness_version: str
    workspace_id: str
    approval_ids: list[str] = field(default_factory=list)
    environment_fingerprint: EnvironmentFingerprint | None = None
    status: RunStatus = RunStatus.PENDING_APPROVAL
    started_at: datetime | None = None
    completed_at: datetime | None = None
    exit_code: int | None = None
    termination_reason: str | None = None
    resource_usage: dict[str, Any] = field(default_factory=dict)
    error: str | None = None
    stdout_artifact: str | None = None
    stderr_artifact: str | None = None

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["status"] = self.status.value
        data["started_at"] = _iso(self.started_at)
        data["completed_at"] = _iso(self.completed_at)
        data["environment_fingerprint"] = (
            self.environment_fingerprint.to_dict() if self.environment_fingerprint else None
        )
        return data


@dataclass(frozen=True)
class ResultRecord:
    result_id: str
    experiment_id: str
    run_id: str
    status: ResultStatus
    gate_results: list[GateResult]
    metrics: list[MetricResult]
    artifacts: list[ArtifactRecord]
    environment: EnvironmentFingerprint
    started_at: datetime
    finished_at: datetime
    runner_version: str
    exit_code: int | None
    summary: str = ""
    supersedes_result_id: str | None = None
    review_status: str = "NONE"

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["status"] = self.status.value
        data["gate_results"] = [g.to_dict() for g in self.gate_results]
        data["metrics"] = [m.to_dict() for m in self.metrics]
        data["artifacts"] = [a.to_dict() for a in self.artifacts]
        data["environment"] = self.environment.to_dict()
        data["started_at"] = _iso(self.started_at)
        data["finished_at"] = _iso(self.finished_at)
        return data


@dataclass(frozen=True)
class RunnerRegistration:
    runner_id: str
    runner_version: str
    description: str
    enabled: bool
    execution_modes: list[str]
    risk_levels: list[str]
    config: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        return data
