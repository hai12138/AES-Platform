"""S12 unit tests: change sets, executors, diff verification."""

from __future__ import annotations

from pathlib import Path

from aes_migration.executors import (
    ChangePlanner,
    ConfigurationExecutor,
    ManualExecutor,
    TemplateExecutor,
    VerificationExecutor,
    verify_diff_matches,
)
from aes_migration.model import Change, ChangeSet


def test_change_planner_rejects_outside_paths(tmp_path: Path) -> None:
    repo = _repo(tmp_path)
    planner = ChangePlanner(repo)
    stage = {
        "stage_id": "STG-1",
        "expected_changes": [
            {"path": str(tmp_path / "outside.txt"), "change_type": "MODIFY", "content": "x"}
        ],
    }
    import pytest

    with pytest.raises(ValueError):
        planner.plan(
            stage=stage,
            project_fingerprint="fp",
            allowed_paths=[tmp_path / "src"],
        )


def test_change_planner_and_diff_verification(tmp_path: Path) -> None:
    repo = _repo(tmp_path)
    src = tmp_path / "src"
    src.mkdir()
    (src / "agent.py").write_text("old\n", encoding="utf-8")
    from aes_migration.storage.repository import _new_id
    from aes_migration.model import MigrationStage
    from aes_migration.enums import StageStatus

    stage_row = MigrationStage(
        stage_id="STG-2",
        migration_plan_id="MPL-TEST",
        sequence=1,
        title="test stage",
        status=StageStatus.PLANNED.value,
    )
    repo.save_migration_plan(
        {
            "migration_plan_id": "MPL-TEST",
            "project_id": "p-test",
            "baseline_id": "BL-TEST",
            "content_hash": "x" * 64,
            "status": "DRAFT",
        },
        payload={"migration_plan_id": "MPL-TEST", "project_id": "p-test", "baseline_id": "BL-TEST"},
        version="1.0.0",
    )
    repo.save_stage(stage_row.to_dict(), plan_id="MPL-TEST")
    planner = ChangePlanner(repo)
    stage = {
        "stage_id": "STG-2",
        "expected_changes": [
            {
                "path": str(src / "agent.py"),
                "change_type": "MODIFY",
                "content": "new\n",
                "reason": "fix",
                "rule_ids": ["AES-1"],
                "gap_ids": ["GAP-1"],
            }
        ],
        "commands": [["pytest", "-q"]],
    }
    change_set = planner.plan(
        stage=stage,
        project_fingerprint="fp",
        allowed_paths=[src],
    )
    assert change_set.changes[0].before_hash != ""
    assert change_set.changes[0].after_hash != ""
    result = TemplateExecutor().execute(change_set=change_set, root=tmp_path)
    assert result["status"] == "COMPLETED"
    verification = verify_diff_matches(change_set, tmp_path)
    assert verification["matches"] is True
    # Tamper -> mismatch detected.
    (src / "agent.py").write_text("tampered\n", encoding="utf-8")
    verification = verify_diff_matches(change_set, tmp_path)
    assert verification["matches"] is False
    assert verification["mismatches"]


def test_configuration_executor_merges(tmp_path: Path) -> None:
    config = tmp_path / ".aes" / "project.yaml"
    config.parent.mkdir(parents=True)
    config.write_text("project_id: p\n", encoding="utf-8")
    change_set = ChangeSet(
        change_set_id="CS-1",
        stage_id="STG-1",
        project_fingerprint="fp",
        changes=[
            Change(
                change_id="C1",
                change_type="CONFIG",
                path=str(config),
                content='{"profiles": ["base-agent"]}',
            )
        ],
    )
    result = ConfigurationExecutor().execute(change_set=change_set, root=tmp_path)
    assert result["updated"] == [str(config)]
    text = config.read_text(encoding="utf-8")
    assert "base-agent" in text and "project_id: p" in text


def test_manual_and_verification_executors(tmp_path: Path) -> None:
    change_set = ChangeSet(
        change_set_id="CS-2",
        stage_id="STG-2",
        project_fingerprint="fp",
        changes=[],
        commands=[["python", "-c", "print('ok')"]],
    )
    manual = ManualExecutor().execute(change_set=change_set, root=tmp_path)
    assert manual["status"] == "MANUAL"
    verified = VerificationExecutor().execute(change_set=change_set, root=tmp_path)
    assert verified["results"][0]["exit_code"] == 0
    assert verified["results"][0]["executed"] is True


def _repo(tmp_path: Path):
    from aes_storage.engine import build_sqlite_url, open_storage
    from aes_storage.migrate import upgrade_to_head
    from aes_migration.storage.repository import MigrationRepository

    url = build_sqlite_url(tmp_path / "db.sqlite3")
    upgrade_to_head(url)
    return MigrationRepository(open_storage(url))
