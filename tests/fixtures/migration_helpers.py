"""Shared S12 fixtures: project creation and migration harness."""

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Any

from aes_evaluation.model.enums import CaseCategory, ResetStrategy
from aes_evaluation.model.types import EvaluationCase, EvaluationDataset
from aes_evaluation.runtime.adapters import FixtureRuntimeAdapter, RuntimeAdapterRegistry
from aes_evaluation.service import EvaluationService
from aes_evaluation.storage.repository import EvaluationRepository
from aes_migration.baseline import BaselineService
from aes_migration.blueprint import BlueprintService
from aes_migration.distill import ExperienceDistillationService
from aes_migration.gaps import GapMatrixService
from aes_migration.intent import IntentService
from aes_migration.lock import ProjectLockService
from aes_migration.migrate import MigrationService
from aes_migration.project import ProjectService
from aes_migration.storage.repository import MigrationRepository
from aes_migration.templates import TemplateRegistry, TransactionalGenerator
from aes_migration.worktree import GitWorktreeManager
from tests.fixtures.project_helpers import build_audit_harness, write_project


def default_dataset() -> EvaluationDataset:
    case = EvaluationCase(
        case_id="fixture-smoke",
        title="Fixture smoke case",
        category=CaseCategory.SINGLE_TURN,
        input="hello",
        expected_output="hello",
        required_facts=[],
        scorers=["exact_match"],
        gates=[
            {
                "gate_id": "g-exact",
                "metric_id": "score:exact_match",
                "type": "THRESHOLD",
                "operator": ">=",
                "expected": 1,
                "blocking": True,
            }
        ],
    )
    return EvaluationDataset(
        dataset_id="DS-MCP-DEFAULT",
        version="1.0.0",
        title="AES S12 default fixture dataset",
        description="Local deterministic smoke dataset.",
        project_profiles=["base-agent"],
        standard_snapshot="SNAP-TEST",
        cases=[case],
        reset_strategy=ResetStrategy.NONE,
        content_hash="s12-default-dataset-v1",
    )


def git_init_commit(root: Path) -> None:
    """Initialize a local git repo and commit everything (argv-only)."""
    subprocess.run(["git", "init", str(root)], capture_output=True, text=True, encoding="utf-8", errors="replace", check=False)
    subprocess.run(["git", "-C", str(root), "config", "user.email", "aes@test.local"], capture_output=True, check=False)
    subprocess.run(["git", "-C", str(root), "config", "user.name", "AES Test"], capture_output=True, check=False)
    subprocess.run(["git", "-C", str(root), "add", "-A"], capture_output=True, text=True, encoding="utf-8", errors="replace", check=False)
    subprocess.run(
        ["git", "-C", str(root), "commit", "-m", "fixture baseline"],
        capture_output=True,
        text=True, encoding="utf-8", errors="replace",
        check=False,
    )


def build_migration_harness(
    tmp_path: Path,
    *,
    home: Path | None = None,
) -> dict[str, Any]:
    """Full S12 harness: standards + audit + evaluation + migration services."""
    audit_harness = build_audit_harness(tmp_path, home=home)
    handle = audit_harness["handle"]
    repository = MigrationRepository(handle)
    templates = TemplateRegistry(repository)
    repo_root = Path(__file__).resolve().parents[2]
    templates.load(repo_root / "templates" / "projects")
    adapters = RuntimeAdapterRegistry()
    adapters.register(FixtureRuntimeAdapter())
    evaluation = EvaluationService(EvaluationRepository(handle), adapter_registry=adapters)
    dataset = default_dataset()
    evaluation.repository.save_dataset(dataset)
    worktrees = GitWorktreeManager(repository, controlled_root=tmp_path / "worktrees")
    migration = MigrationService(
        repository,
        worktree_manager=worktrees,
        audit_service=audit_harness["audit_service"],
        evaluation_service=evaluation,
        dataset=dataset,
    )
    baseline = BaselineService(
        repository,
        inspector=audit_harness["inspector"],
        audit_service=audit_harness["audit_service"],
        evaluation_service=evaluation,
        dataset=dataset,
    )
    intent = IntentService(repository)
    blueprint = BlueprintService(repository)
    project = ProjectService(
        repository,
        templates=templates,
        generator=TransactionalGenerator(repository),
    )
    lock = ProjectLockService(repository)
    gaps = GapMatrixService(repository)
    distill = ExperienceDistillationService(repository)
    return {
        **audit_harness,
        "audit": audit_harness["audit_service"],
        "inspector": audit_harness["inspector"],
        "repository": repository,
        "templates": templates,
        "evaluation": evaluation,
        "dataset": dataset,
        "worktrees": worktrees,
        "migration": migration,
        "baseline": baseline,
        "intent": intent,
        "blueprint": blueprint,
        "project": project,
        "lock": lock,
        "gaps": gaps,
        "distill": distill,
        "repo_root": repo_root,
    }
