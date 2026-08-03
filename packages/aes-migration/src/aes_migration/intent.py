"""Project Intent and requirement decisions (S12 §5-§6)."""

from __future__ import annotations

import uuid
from typing import Any

from aes_migration.enums import IntentStatus, ProjectType, RequirementDecision
from aes_migration.model import ProjectIntent, RequirementDecision as RequirementDecisionModel, content_hash
from aes_migration.storage.repository import MigrationRepository


def _new_id(prefix: str) -> str:
    return f"{prefix}-" + uuid.uuid4().hex[:12].upper()


REQUIREMENT_DIMENSIONS = [
    "needs_agent",
    "agent_topology",
    "needs_rag",
    "needs_memory",
    "needs_write_tools",
    "needs_mcp",
    "needs_realtime",
    "needs_multimodal",
    "needs_human_approval",
    "high_risk_operations",
    "model_location",
    "needs_runtime_evaluation",
    "needs_observability",
    "needs_offline",
    "has_data_source",
    "has_cost_budget",
]


class IntentService:
    """Create, version and accept Project Intents; record requirement decisions."""

    def __init__(self, repository: MigrationRepository) -> None:
        self.repository = repository

    def create(
        self,
        *,
        project_id: str,
        project_type: str,
        title: str,
        business_goal: str,
        **kwargs: Any,
    ) -> dict[str, Any]:
        if project_type not in {item.value for item in ProjectType}:
            raise ValueError(f"unknown project type {project_type!r}")
        if not business_goal.strip():
            raise ValueError("business_goal is required")
        intent = ProjectIntent(
            intent_id=_new_id("INT"),
            version="1.0.0",
            project_id=project_id,
            project_type=project_type,
            title=title,
            business_goal=business_goal,
            **{
                key: value
                for key, value in kwargs.items()
                if key in ProjectIntent.__dataclass_fields__
            },
        )
        intent.content_hash = content_hash(intent._hashable())
        payload = intent.to_dict()
        self.repository.save_intent(intent.to_dict(), payload=payload, version=intent.version)
        return intent.to_dict()

    def new_version(self, intent_id: str, *, changes: dict[str, Any]) -> dict[str, Any]:
        current = self.repository.get_intent(intent_id)
        if current is None:
            raise ValueError(f"unknown intent {intent_id}")
        if current.get("status") == IntentStatus.ACCEPTED.value:
            raise ValueError("accepted intents cannot be modified in place")
        major = int(current["version"].split(".")[0]) + 1
        version = f"{major}.0.0"
        merged = {**current, **changes, "version": version, "intent_id": intent_id}
        merged.pop("content_hash", None)
        merged["content_hash"] = content_hash(merged)
        merged.pop("status", None)
        self.repository.save_intent(
            {**merged, "status": current.get("status", "DRAFT")},
            payload=merged,
            version=version,
        )
        return merged

    def accept(self, intent_id: str, *, reason: str = "") -> dict[str, Any]:
        intent = self.repository.get_intent(intent_id)
        if intent is None:
            raise ValueError(f"unknown intent {intent_id}")
        if intent.get("open_questions"):
            return {
                "intent_id": intent_id,
                "status": "REVIEW_REQUIRED",
                "message": "intent has open questions; resolve before acceptance",
                "open_questions": intent["open_questions"],
            }
        self.repository.save_intent(
            {**intent, "status": IntentStatus.ACCEPTED.value, "content_hash": intent["content_hash"]},
            payload=intent,
            version=intent["version"],
        )
        return {"intent_id": intent_id, "status": "ACCEPTED", "version": intent["version"]}

    def requirement_decisions(self, intent: dict[str, Any]) -> list[dict[str, Any]]:
        """Derive deterministic requirement decisions from the intent."""
        project_type = intent.get("project_type")
        decisions: list[dict[str, Any]] = []
        explicit = intent.get("explicit_decisions", {})

        def decide(dimension: str, fallback: str, rationale: str) -> None:
            value = explicit.get(dimension, fallback)
            decisions.append(
                RequirementDecisionModel(
                    dimension=dimension,
                    decision=value,
                    rationale=rationale if value == fallback else "user decision",
                ).to_dict()
            )

        decide("needs_agent", "CONFIRMED" if project_type != ProjectType.NON_AGENT_PROJECT.value else "REJECTED", "project type implies agent or not")
        decide("agent_topology", "single", "no evidence for multi-agent by default")
        decide("needs_rag", "REJECTED", "no retrieval requirement stated")
        decide("needs_memory", "REJECTED", "no persistent state requirement stated")
        decide("needs_write_tools", "ASSUMED" if "tool" in project_type else "REJECTED", "tool profiles imply write tools with approval")
        decide("needs_mcp", "ASSUMED" if "tool" in project_type else "REJECTED", "MCP is optional unless tool use is required")
        decide("needs_realtime", "REJECTED", "no realtime requirement stated")
        decide("needs_multimodal", "REJECTED", "no multimodal requirement stated")
        decide("needs_human_approval", "CONFIRMED" if intent.get("risk_tolerance") in ("HIGH", "CRITICAL") else "RECOMMENDED", "risk tolerance drives approval")
        decide("high_risk_operations", "REJECTED", "no high-risk operations stated")
        decide("model_location", "LOCAL", "local-first default")
        decide("needs_runtime_evaluation", "CONFIRMED", "AES projects require runtime evaluation")
        decide("needs_observability", "RECOMMENDED", "observability recommended for agents")
        decide("needs_offline", "ASSUMED", "offline capability assumed unless cloud required")
        decide("has_data_source", "OPEN" if not intent.get("existing_assets") else "CONFIRMED", "data source must be confirmed")
        decide("has_cost_budget", "OPEN" if not intent.get("cost_expectations") else "CONFIRMED", "cost budget must be confirmed")
        return decisions
