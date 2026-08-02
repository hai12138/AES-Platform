"""StaticValidator interface and registry."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any

from aes_validator.model.enums import FindingStatus, Severity
from aes_validator.model.types import Evidence
from aes_validator.resolution import ResolvedStandard
from aes_validator.version import VALIDATOR_VERSION


@dataclass(frozen=True)
class ValidatorContext:
    project_id: str
    audit_id: str
    rule: dict[str, Any]
    files: dict[str, str]
    file_entries: list[Any]
    inventory: dict[str, Any]
    detections: list[Any]
    standard: ResolvedStandard
    parameters: dict[str, Any]
    evidence: Any


@dataclass(frozen=True)
class ValidatorOutcome:
    status: FindingStatus
    severity: Severity
    confidence: float
    message: str
    file: str = ""
    start_line: int | None = None
    end_line: int | None = None
    evidence: list[Evidence] = field(default_factory=list)


class StaticValidator(ABC):
    """A deterministic validator; never calls a model."""

    validator_id: str
    version: str = VALIDATOR_VERSION
    supported_rule_ids: list[str] = []
    supported_capabilities: list[str] = []
    supported_languages: list[str] = []
    supported_frameworks: list[str] = []
    required_inventory: list[str] = []
    verification_types: list[str] = []
    confidence_model: str = "signal-count"

    @abstractmethod
    def validate(self, context: ValidatorContext) -> ValidatorOutcome:
        ...

    def manifest(self) -> dict[str, Any]:
        return {
            "validator_id": self.validator_id,
            "version": self.version,
            "supported_rule_ids": self.supported_rule_ids,
            "supported_capabilities": self.supported_capabilities,
            "supported_languages": self.supported_languages,
            "supported_frameworks": self.supported_frameworks,
            "required_inventory": self.required_inventory,
            "verification_types": self.verification_types,
            "confidence_model": self.confidence_model,
        }


class ValidatorRegistry:
    def __init__(self) -> None:
        self._validators: list[StaticValidator] = []

    def register(self, validator: StaticValidator) -> None:
        self._validators.append(validator)

    def register_all(self, validators: list[StaticValidator]) -> None:
        for validator in validators:
            self.register(validator)

    @property
    def validators(self) -> list[StaticValidator]:
        return list(self._validators)

    def for_rule(self, rule_id: str) -> list[StaticValidator]:
        return [
            validator
            for validator in self._validators
            if rule_id in validator.supported_rule_ids
        ]

    def versions(self) -> dict[str, str]:
        return {validator.validator_id: validator.version for validator in self._validators}


def default_registry() -> ValidatorRegistry:
    from aes_validator.validators.implementations import (
        AgentLoopValidator,
        EvaluationValidator,
        GovernanceValidator,
        KnowledgeValidator,
        ProjectBasicsValidator,
        SecurityValidator,
        ToolValidator,
    )

    registry = ValidatorRegistry()
    registry.register_all(
        [
            ProjectBasicsValidator(),
            AgentLoopValidator(),
            KnowledgeValidator(),
            ToolValidator(),
            SecurityValidator(),
            GovernanceValidator(),
            EvaluationValidator(),
        ]
    )
    return registry
