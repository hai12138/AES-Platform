"""S12 unit tests: template registry, composition, deterministic rendering."""

from __future__ import annotations

from pathlib import Path

import pytest

from aes_migration.templates import TemplateRegistry, render_template


CONTEXT = {
    "project_id": "p1",
    "project_name": "p1",
    "language": "python",
    "profiles": "base-agent",
    "standard_release": "1.0.0",
    "standard_snapshot": "SNAP-1",
    "agent_topology": "single",
}


def test_template_registry_loads_all(tmp_path: Path) -> None:
    registry = TemplateRegistry()
    templates = registry.load(Path("templates/projects"))
    assert {"base-agent", "rag-agent", "tool-agent", "coding-agent", "multi-agent", "high-risk-agent"} <= set(templates)


def test_render_unresolved_token_raises() -> None:
    with pytest.raises(ValueError):
        render_template("{{missing}}", {})


def test_compose_deterministic_and_conflict_free(tmp_path: Path) -> None:
    registry = TemplateRegistry()
    registry.load(Path("templates/projects"))
    first = registry.compose(["base-agent", "tool-agent"], CONTEXT)
    second = registry.compose(["base-agent", "tool-agent"], CONTEXT)
    assert first == second
    assert ".aes/aes.lock" in first
    assert "src/agent.py" in first
    assert "src/tools.py" in first


def test_compose_conflict_rejected(tmp_path: Path) -> None:
    registry = TemplateRegistry()
    registry.load(Path("templates/projects"))
    registry.templates["base-agent"] = registry.templates["base-agent"]
    # Simulate a conflicting template by injecting a file into an existing spec.
    import dataclasses

    base = registry.templates["base-agent"]
    files = dict(base.files)
    files["README.md.tpl"] = "different content"
    from aes_migration.templates import TemplateSpec

    registry.templates["conflict"] = TemplateSpec(
        template_id="conflict",
        version="1.0.0",
        supported_profiles=[],
        files=files,
    )
    with pytest.raises(ValueError):
        registry.compose(["base-agent", "conflict"], CONTEXT)


def test_generation_plan_blocks_non_empty_dir(tmp_path: Path) -> None:
    registry = TemplateRegistry()
    registry.load(Path("templates/projects"))
    target = tmp_path / "project"
    target.mkdir()
    (target / "existing.txt").write_text("keep", encoding="utf-8")
    blueprint = {
        "blueprint_id": "BLP-1",
        "project_intent": "INT-1",
        "language": "python",
        "selected_profiles": ["base-agent"],
        "standard_release": "1.0.0",
        "standard_snapshot": "SNAP-1",
        "agent_topology": "single",
    }
    plan = registry.plan_generation(
        project_id="p1",
        blueprint=blueprint,
        template_ids=["base-agent"],
        target_directory=target,
        context=CONTEXT,
    )
    assert plan["blocked"] is True
    assert "not empty" in plan["reason"]
    empty = tmp_path / "empty"
    plan2 = registry.plan_generation(
        project_id="p1",
        blueprint=blueprint,
        template_ids=["base-agent"],
        target_directory=empty,
        context=CONTEXT,
    )
    assert plan2["blocked"] is False
