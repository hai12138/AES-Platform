"""Project Blueprint and Architecture Decisions (S12 §7-§9)."""

from __future__ import annotations

import uuid
from typing import Any

from aes_migration.enums import BlueprintStatus, DecisionStatus, RequirementDecision
from aes_migration.model import ArchitectureDecision, ProjectBlueprint, content_hash
from aes_migration.storage.repository import MigrationRepository


def _new_id(prefix: str) -> str:
    return f"{prefix}-" + uuid.uuid4().hex[:12].upper()


class BlueprintService:
    def __init__(self, repository: MigrationRepository) -> None:
        self.repository = repository

    def build(
        self,
        *,
        intent: dict[str, Any],
        selected_profiles: list[str],
        standard_release: str,
        standard_snapshot: str,
        language: str = "python",
        decisions: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        decisions = decisions or {}
        blueprint = ProjectBlueprint(
            blueprint_id=_new_id("BLP"),
            version="1.0.0",
            project_intent=intent["intent_id"],
            project_id=intent.get("project_id", ""),
            project_type=intent["project_type"],
            selected_profiles=selected_profiles,
            standard_release=standard_release,
            standard_snapshot=standard_snapshot,
            language=language,
            rag=bool(decisions.get("needs_rag") in ("CONFIRMED", "RECOMMENDED")),
            memory=bool(decisions.get("needs_memory") in ("CONFIRMED", "RECOMMENDED")),
            mcp=bool(decisions.get("needs_mcp") in ("CONFIRMED", "RECOMMENDED", "ASSUMED")),
            agent_topology=(
                "multi" if decisions.get("agent_topology") == "multi" else "single"
            ),
            evaluation=["static-audit", "runtime-fixture"],
            security={
                "approval_required": True,
                "no_arbitrary_shell": True,
                "no_secret_in_code": True,
            },
            observability=True,
            acceptance_gates=[
                "static-audit-no-must-fail",
                "runtime-fixture-gates",
                "release-gate-allow",
            ],
            assumed_decisions=[
                dimension
                for dimension, decision in decisions.items()
                if decision == RequirementDecision.ASSUMED.value
            ],
        )
        blueprint.content_hash = content_hash(blueprint.to_dict())
        self.repository.save_blueprint(
            blueprint.to_dict(),
            payload=blueprint.to_dict(),
            version=blueprint.version,
            project_id=intent["project_id"],
        )
        return blueprint.to_dict()

    def validate(self, blueprint: dict[str, Any]) -> dict[str, Any]:
        errors: list[str] = []
        if not blueprint.get("standard_snapshot"):
            errors.append("blueprint must bind a standard snapshot")
        if not blueprint.get("selected_profiles"):
            errors.append("blueprint must select profiles")
        if not blueprint.get("acceptance_gates"):
            errors.append("blueprint must define acceptance gates")
        if not blueprint.get("evaluation"):
            errors.append("blueprint must define evaluation")
        if not blueprint.get("security"):
            errors.append("blueprint must define security boundaries")
        if blueprint.get("agent_topology") == "multi" and not blueprint.get("assumed_decisions"):
            errors.append("multi-agent topology requires explicit evidence or assumption")
        valid = not errors
        if valid:
            data = dict(blueprint)
            data["status"] = BlueprintStatus.VALIDATED.value
            data["content_hash"] = blueprint.get("content_hash") or content_hash(data)
            self.repository.save_blueprint(
                {**data, "content_hash": blueprint.get("content_hash", "")},
                payload=data,
                version=data["version"],
                project_id=data.get("project_id", ""),
            )
        return {"blueprint_id": blueprint.get("blueprint_id"), "valid": valid, "errors": errors}

    def accept(self, blueprint_id: str, *, reason: str = "") -> dict[str, Any]:
        blueprint = self.repository.get_blueprint(blueprint_id)
        if blueprint is None:
            raise ValueError(f"unknown blueprint {blueprint_id}")
        validation = self.validate(blueprint)
        if not validation["valid"]:
            return {"blueprint_id": blueprint_id, "status": "BLOCKED", "errors": validation["errors"]}
        data = dict(blueprint)
        data["status"] = BlueprintStatus.ACCEPTED.value
        self.repository.save_blueprint(
            {**data, "content_hash": blueprint.get("content_hash", "")},
            payload=data,
            version=data["version"],
            project_id=data.get("project_id", ""),
        )
        return {"blueprint_id": blueprint_id, "status": "ACCEPTED", "version": data["version"]}

    def record_decision(
        self,
        *,
        project_id: str,
        title: str,
        decision: str,
        context: str = "",
        alternatives: list[str] | None = None,
        affected_rules: list[str] | None = None,
        status: str = DecisionStatus.ACCEPTED.value,
    ) -> dict[str, Any]:
        record = ArchitectureDecision(
            decision_id=_new_id("ADR"),
            project_id=project_id,
            title=title,
            status=status,
            context=context,
            decision=decision,
            alternatives=alternatives or [],
            affected_rules=affected_rules or [],
        )
        data = record.to_dict()
        data["content_hash"] = content_hash(data)
        self.repository.save_decision(data)
        return data
