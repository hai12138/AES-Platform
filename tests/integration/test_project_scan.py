"""S8 inspector integration: scan -> inventory -> graph -> recommendations."""

from __future__ import annotations

from pathlib import Path

from tests.fixtures.project_helpers import (
    build_audit_harness,
    rag_agent_project,
    write_project,
)


def test_python_agent_inspection_end_to_end(tmp_path: Path) -> None:
    harness = build_audit_harness(tmp_path)
    project = write_project(tmp_path / "p", rag_agent_project())
    result = harness["inspector"].inspect(project)
    assert result["status"] == "COMPLETED"
    assert result["partial"] is False
    assert result["file_count"] >= 3
    assert result["content_fingerprint"]
    assert "language:python" in result["capabilities"]
    assert any(cap.startswith("framework:langchain") for cap in result["capabilities"])
    # Persisted inventory readable via repository.
    inventory = harness["inspector_repository"].get_inventory(result["scan_id"])
    assert inventory["project_id"] == result["project_id"]
    harness["handle"].close()


def test_inspection_is_idempotent_same_scan_id(tmp_path: Path) -> None:
    harness = build_audit_harness(tmp_path)
    project = write_project(tmp_path / "p", {"README.md": "# X\n", "a.py": "print(1)\n"})
    first = harness["inspector"].inspect(project)
    second = harness["inspector"].inspect(project)
    assert first["scan_id"] == second["scan_id"]
    assert first["content_fingerprint"] == second["content_fingerprint"]
    harness["handle"].close()


def test_profile_recommendations_persisted(tmp_path: Path) -> None:
    harness = build_audit_harness(tmp_path)
    project = write_project(
        tmp_path / "p",
        {"agent.py": "import os\nos.remove('/tmp/x')\n", "README.md": "# A\n"},
    )
    result = harness["inspector"].inspect(project)
    from sqlalchemy import select

    from aes_inspector.storage.models import ProfileRecommendationModel

    with harness["handle"].session() as session:
        rows = session.scalars(
            select(ProfileRecommendationModel).where(
                ProfileRecommendationModel.scan_id == result["scan_id"]
            )
        ).all()
    profile_ids = {row.profile_id for row in rows}
    assert "base-agent" in profile_ids
    assert "high-risk-agent" in profile_ids
    harness["handle"].close()


def test_scan_limits_via_project_config(tmp_path: Path) -> None:
    harness = build_audit_harness(tmp_path)
    project = write_project(
        tmp_path / "p",
        {
            ".aes/project.yaml": (
                "project_id: limited\nprofiles: [base-agent]\n"
                "scan_limits:\n  max_files: 2\n"
            ),
            "a.py": "x",
            "b.py": "y",
            "c.py": "z",
        },
    )
    from aes_inspector.scan.boundary import ScanLimits

    result = harness["inspector"].inspect(
        project, limits=ScanLimits(max_files=2)
    )
    assert result["partial"] is True
    harness["handle"].close()
