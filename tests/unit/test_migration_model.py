"""S12 unit tests: enums, intents, blueprints, decisions, locks."""

from __future__ import annotations

import pytest

from aes_migration.blueprint import BlueprintService
from aes_migration.enums import (
    AcceptanceStatus,
    GapStatus,
    MigrationStrategy,
    ProjectType,
    RequirementDecision,
    StageStatus,
)
from aes_migration.intent import IntentService
from aes_migration.model import content_hash


def test_project_type_vocabulary() -> None:
    assert {item.value for item in ProjectType} == {
        "NEW_PROJECT", "EXISTING_PROJECT", "PARTIAL_PROJECT",
        "LEGACY_PROJECT", "NON_AGENT_PROJECT", "UNKNOWN_PROJECT",
    }


def test_stage_status_vocabulary() -> None:
    assert [item.value for item in StageStatus] == [
        "PLANNED", "READY_FOR_APPROVAL", "APPROVED", "PREPARING", "EXECUTING",
        "VERIFYING", "PASSED", "FAILED", "ROLLED_BACK", "BLOCKED",
        "CANCELLED", "SUPERSEDED",
    ]


def test_gap_and_strategy_vocabulary() -> None:
    assert {item.value for item in GapStatus} == {
        "CONFIRMED", "REVIEW_REQUIRED", "NOT_CHECKED", "EXEMPTED",
        "BLOCKED", "NOT_APPLICABLE", "RESOLVED",
    }
    assert MigrationStrategy.IN_PLACE_INCREMENTAL.value == "IN_PLACE_INCREMENTAL"
    assert AcceptanceStatus.ACCEPTED.value == "ACCEPTED"
    assert RequirementDecision.ASSUMED.value == "ASSUMED"


def test_content_hash_deterministic() -> None:
    a = content_hash({"x": 1, "y": [2, 3]})
    b = content_hash({"y": [2, 3], "x": 1})
    assert a == b
    assert len(a) == 64


def test_intent_requires_goal_and_type(_repo) -> None:
    service = IntentService(_repo)
    with pytest.raises(ValueError):
        service.create(project_id="p", project_type="BOGUS", title="t", business_goal="g")
    with pytest.raises(ValueError):
        service.create(project_id="p", project_type="NEW_PROJECT", title="t", business_goal=" ")
    intent = service.create(
        project_id="p1", project_type="NEW_PROJECT", title="Agent", business_goal="Build an agent"
    )
    assert intent["intent_id"].startswith("INT-")
    assert intent["version"] == "1.0.0"
    assert len(intent["content_hash"]) == 64


def test_intent_version_and_accept(_repo) -> None:
    service = IntentService(_repo)
    intent = service.create(
        project_id="p2", project_type="EXISTING_PROJECT", title="Migrate", business_goal="Migrate a project"
    )
    assert service.accept(intent["intent_id"])["status"] == "ACCEPTED"
    with pytest.raises(ValueError):
        service.new_version(intent["intent_id"], changes={"title": "Changed"})
    intent2 = service.create(
        project_id="p3",
        project_type="NEW_PROJECT",
        title="Open",
        business_goal="Goal",
        open_questions=["framework?"],
    )
    result = service.accept(intent2["intent_id"])
    assert result["status"] == "REVIEW_REQUIRED"


def test_requirement_decisions_defaults(_repo) -> None:
    service = IntentService(_repo)
    intent = service.create(
        project_id="p4", project_type="NEW_PROJECT", title="A", business_goal="B"
    )
    decisions = {d["dimension"]: d["decision"] for d in service.requirement_decisions(intent)}
    assert decisions["needs_agent"] == "CONFIRMED"
    assert decisions["agent_topology"] == "single"
    assert decisions["needs_rag"] == "REJECTED"
    assert decisions["has_cost_budget"] == "OPEN"


def test_blueprint_build_validate_accept(_repo) -> None:
    intent_service = IntentService(_repo)
    intent = intent_service.create(
        project_id="p5", project_type="NEW_PROJECT", title="B", business_goal="C"
    )
    blueprint_service = BlueprintService(_repo)
    blueprint = blueprint_service.build(
        intent=intent,
        selected_profiles=["base-agent"],
        standard_release="1.0.0",
        standard_snapshot="SNAP-1",
        decisions={"needs_rag": "REJECTED", "agent_topology": "single"},
    )
    assert blueprint["blueprint_id"].startswith("BLP-")
    validation = blueprint_service.validate(blueprint)
    assert validation["valid"] is True
    assert blueprint_service.accept(blueprint["blueprint_id"])["status"] == "ACCEPTED"
    decisions = blueprint_service.record_decision(
        project_id="p5",
        title="framework choice",
        decision="keep simple",
        alternatives=["fastapi", "django"],
    )
    assert decisions["alternatives"]
    assert _repo.list_decisions("p5")[0]["decision_id"] == decisions["decision_id"]


def test_blueprint_invalid_without_snapshot(_repo) -> None:
    blueprint_service = BlueprintService(_repo)
    blueprint = blueprint_service.build(
        intent={
            "intent_id": "INT-X",
            "project_id": "px",
            "project_type": "NEW_PROJECT",
        },
        selected_profiles=["base-agent"],
        standard_release="",
        standard_snapshot="",
        decisions={},
    )
    validation = blueprint_service.validate(blueprint)
    assert validation["valid"] is False
    assert "standard snapshot" in validation["errors"][0]


@pytest.fixture
def _repo(tmp_path):
    from aes_storage.engine import build_sqlite_url, open_storage
    from aes_storage.migrate import upgrade_to_head

    url = build_sqlite_url(tmp_path / "db.sqlite3")
    upgrade_to_head(url)
    from aes_migration.storage.repository import MigrationRepository

    return MigrationRepository(open_storage(url))
