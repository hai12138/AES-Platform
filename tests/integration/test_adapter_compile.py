"""S11 integration: canonical skill -> host artifact compilation."""

from __future__ import annotations

from pathlib import Path

import pytest

from aes_adapters.adapters import ADAPTERS, HostArtifactCompiler, parse_skill_dir
from tests.fixtures.hosts_helpers import build_host_artifacts, build_mcp_harness


def test_all_nine_adapters_compile_all_skills(tmp_path: Path) -> None:
    harness = build_mcp_harness(tmp_path, build_skills=True)
    hashes = build_host_artifacts(harness)
    assert set(hashes) == set(ADAPTERS)
    for adapter_id, skills in hashes.items():
        assert len(skills) == 16, f"{adapter_id} compiled {len(skills)} skills"
        assert all(hash_value for hash_value in skills.values())
    harness["handle"].close()


def test_host_artifact_reproducible(tmp_path: Path) -> None:
    harness = build_mcp_harness(tmp_path, build_skills=True)
    canonical = Path(harness["canonical_root"])
    skill_dir = sorted(skill_md.parent for skill_md in canonical.rglob("SKILL.md"))[0]
    first = HostArtifactCompiler(output_root=tmp_path / "out1").compile_skill(
        adapter_id="claude-code",
        skill_dir=skill_dir,
        canonical_skill_release="S10-RELEASE",
    )
    second = HostArtifactCompiler(output_root=tmp_path / "out2").compile_skill(
        adapter_id="claude-code",
        skill_dir=skill_dir,
        canonical_skill_release="S10-RELEASE",
    )
    assert first.artifact_hash == second.artifact_hash
    assert first.generated_files == second.generated_files
    harness["handle"].close()


def test_artifact_contains_skill_md_and_manifest(tmp_path: Path) -> None:
    harness = build_mcp_harness(tmp_path, build_skills=True)
    canonical = Path(harness["canonical_root"])
    skill_dir = sorted(skill_md.parent for skill_md in canonical.rglob("SKILL.md"))[0]
    output = tmp_path / "out"
    artifact = HostArtifactCompiler(output_root=output).compile_skill(
        adapter_id="codex",
        skill_dir=skill_dir,
        canonical_skill_release="S10-RELEASE",
    )
    target = output / "codex" / skill_dir.name
    assert (target / "SKILL.md").exists()
    skill_md = (target / "SKILL.md").read_text(encoding="utf-8")
    assert skill_md.startswith("---\nname:")
    assert "---\n" in skill_md
    # Canonical skill must never be modified: the compiled body matches source.
    source_md = (skill_dir / "SKILL.md").read_text(encoding="utf-8")
    assert skill_md.split("---", 2)[2].strip() == source_md.split("---", 2)[2].strip()
    harness["handle"].close()


def test_adapter_never_modifies_canonical(tmp_path: Path) -> None:
    harness = build_mcp_harness(tmp_path, build_skills=True)
    canonical = Path(harness["canonical_root"])
    skill_dir = sorted(skill_md.parent for skill_md in canonical.rglob("SKILL.md"))[0]
    before = (skill_dir / "SKILL.md").read_bytes()
    for adapter_id in ADAPTERS:
        HostArtifactCompiler(output_root=tmp_path / adapter_id).compile_skill(
            adapter_id=adapter_id,
            skill_dir=skill_dir,
            canonical_skill_release="S10-RELEASE",
        )
    after = (skill_dir / "SKILL.md").read_bytes()
    assert before == after
    harness["handle"].close()


def test_adapter_capability_boundaries() -> None:
    mcp_only = ADAPTERS["mcp-only"].capability_mapping()
    assert mcp_only["skills"] == "UNSUPPORTED"
    assert mcp_only["mcp_tools"] == "SUPPORTED"
    copilot = ADAPTERS["github-copilot"].capability_mapping()
    assert copilot["mcp_resources"] == "UNSUPPORTED"
    cli_only = ADAPTERS["cli-only"].capability_mapping()
    assert cli_only["skills"] == "UNSUPPORTED"


def test_copilot_surfaces_not_merged(tmp_path: Path) -> None:
    harness = build_mcp_harness(tmp_path)
    detection = harness["integration"].detect("github-copilot")
    surfaces = {run["surface_id"]: run["capabilities"] for run in detection["detection_runs"]}
    assert "cli" in surfaces and "cloud-agent" in surfaces and "code-review" in surfaces
    assert surfaces["code-review"]["mcp_tools"] == "UNSUPPORTED"
    assert surfaces["cli"]["mcp_tools"] == "SUPPORTED"
    assert surfaces["cloud-agent"]["mcp_tools"] == "SUPPORTED"
    assert surfaces["ide-agent"]["mcp_resources"] == "UNSUPPORTED"
    harness["handle"].close()
