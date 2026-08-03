"""S12 CLI commands: aes project / migrate / worktree / experience."""

from __future__ import annotations

import json
from contextlib import contextmanager
from pathlib import Path
from typing import Any

import typer
import yaml

from aes_core.config.model import default_aes_home
from aes_core.config.runtime import RuntimeConfig
from aes_core.errors import AesError
from aes_evaluation.dataset import load_dataset
from aes_evaluation.runtime.adapters import FixtureRuntimeAdapter, RuntimeAdapterRegistry
from aes_evaluation.service import EvaluationService
from aes_evaluation.storage.repository import EvaluationRepository
from aes_inspector.service import InspectorService
from aes_inspector.storage.repository import InspectorRepository
from aes_migration.baseline import BaselineService
from aes_migration.blueprint import BlueprintService
from aes_migration.distill import ExperienceDistillationService
from aes_migration.executors import ChangePlanner
from aes_migration.gaps import GapMatrixService
from aes_migration.intent import IntentService
from aes_migration.lock import ProjectLockService
from aes_migration.migrate import MigrationService
from aes_migration.project import ProjectService
from aes_migration.reporting import render_html, render_json, render_markdown, render_terminal
from aes_migration.storage.repository import MigrationRepository
from aes_migration.templates import TemplateRegistry, TransactionalGenerator
from aes_migration.worktree import GitWorktreeManager
from aes_storage.engine import create_engine, is_initialized, open_storage
from aes_storage.migrate import upgrade_to_head
from aes_validator.audit import AuditService
from aes_validator.storage.repository import ValidatorRepository
from aes_standards.storage.repository import StandardsRepository

project_app = typer.Typer(help="Project creation and baseline (S12)")
migrate_app = typer.Typer(help="Project migration loop (S12)")
worktree_app = typer.Typer(help="Migration worktrees (S12)")
experience_app = typer.Typer(help="Project experience distillation (S12)")


def _runtime() -> RuntimeConfig:
    return RuntimeConfig.from_defaults()


def _open_storage(config: RuntimeConfig):
    url = str(config.get("storage_url"))
    if not is_initialized(create_engine(url)):
        upgrade_to_head(url)
    return open_storage(url)


def _repo_root() -> Path:
    from aes_core.resources import repo_root_dev

    return repo_root_dev()


def _default_dataset():
    from aes_evaluation.model.enums import CaseCategory, ResetStrategy
    from aes_evaluation.model.types import EvaluationCase, EvaluationDataset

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
        description="Local deterministic smoke dataset (no network, no models).",
        project_profiles=["base-agent"],
        standard_snapshot="SNAP-MCP",
        cases=[case],
        reset_strategy=ResetStrategy.NONE,
        content_hash="s12-default-dataset-v1",
    )


def _migration_components():
    config = _runtime()
    handle = _open_storage(config)
    repository = MigrationRepository(handle)
    repo_root = _repo_root()
    templates = TemplateRegistry(repository)
    templates.load(repo_root / "templates" / "projects")
    standards_repository = StandardsRepository(handle)
    inspector = InspectorService(InspectorRepository(handle))
    audit_service = AuditService(
        standards_repository=standards_repository,
        validator_repository=ValidatorRepository(handle),
        inspector_repository=InspectorRepository(handle),
    )
    adapters = RuntimeAdapterRegistry()
    adapters.register(FixtureRuntimeAdapter())
    evaluation = EvaluationService(EvaluationRepository(handle), adapter_registry=adapters)
    dataset = _default_dataset()
    home = Path(str(config.get("aes_home") or default_aes_home()))
    worktrees = GitWorktreeManager(repository, controlled_root=home / "migration-worktrees")
    migration = MigrationService(
        repository,
        worktree_manager=worktrees,
        audit_service=audit_service,
        evaluation_service=evaluation,
        dataset=dataset,
    )
    baseline = BaselineService(
        repository,
        inspector=inspector,
        audit_service=audit_service,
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
        "handle": handle,
        "repository": repository,
        "templates": templates,
        "standards": standards_repository,
        "inspector": inspector,
        "audit": audit_service,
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
    }


def _emit(data: Any, as_json: bool) -> None:
    if as_json:
        typer.echo(json.dumps(data, ensure_ascii=False, indent=2, default=str))
    else:
        typer.echo(json.dumps(data, ensure_ascii=False, indent=2, default=str))


@contextmanager
def _errors() -> Any:
    try:
        yield
    except AesError as exc:
        typer.echo(f"error: {exc.message}", err=True)
        raise typer.Exit(1)
    except (ValueError, KeyError) as exc:
        typer.echo(f"error: {exc}", err=True)
        raise typer.Exit(2)


# ---------------------------------------------------------------- project


@project_app.command("create")
def project_create(
    intent_file: str = typer.Option("", "--intent", help="YAML intent file"),
    project_id: str = typer.Option("", "--project-id"),
    project_type: str = typer.Option("NEW_PROJECT", "--project-type"),
    title: str = typer.Option("", "--title"),
    goal: str = typer.Option("", "--goal"),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    with _errors():
        components = _migration_components()
        if intent_file:
            data = yaml.safe_load(Path(intent_file).read_text(encoding="utf-8"))
            result = components["intent"].create(
                project_id=data.get("project_id", ""),
                project_type=data.get("project_type", "NEW_PROJECT"),
                title=data.get("title", ""),
                business_goal=data.get("business_goal", ""),
                **{k: v for k, v in data.items() if k not in ("project_id", "project_type", "title", "business_goal")},
            )
        else:
            result = components["intent"].create(
                project_id=project_id or title.lower().replace(" ", "-"),
                project_type=project_type,
                title=title,
                business_goal=goal,
            )
        _emit(result, as_json)


@project_app.command("blueprint")
def project_blueprint(
    project_id: str = typer.Argument(...),
    profiles: str = typer.Option("base-agent", "--profiles"),
    release: str = typer.Option("1.0.0", "--release"),
    snapshot: str = typer.Option("", "--snapshot"),
    language: str = typer.Option("python", "--language"),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    with _errors():
        components = _migration_components()
        intents = components["repository"].list_intents(project_id)
        if not intents:
            typer.echo(f"no intent for project {project_id}", err=True)
            raise typer.Exit(3)
        intent = components["repository"].get_intent(intents[0]["intent_id"])
        decisions = {
            item["dimension"]: item["decision"]
            for item in components["intent"].requirement_decisions(intent)
        }
        blueprint = components["blueprint"].build(
            intent=intent,
            selected_profiles=[p.strip() for p in profiles.split(",") if p.strip()],
            standard_release=release,
            standard_snapshot=snapshot or f"SNAP-{release}",
            language=language,
            decisions=decisions,
        )
        validation = components["blueprint"].validate(blueprint)
        _emit({"blueprint": blueprint, "validation": validation}, as_json)


@project_app.command("generate")
def project_generate(
    project_id: str = typer.Argument(...),
    target: str = typer.Option(".", "--target"),
    approved: bool = typer.Option(False, "--approved"),
    git_init: bool = typer.Option(False, "--git-init"),
    dry_run: bool = typer.Option(False, "--dry-run"),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    with _errors():
        components = _migration_components()
        blueprint_id = _latest_blueprint_id(components, project_id)
        if blueprint_id is None:
            typer.echo(f"no blueprint for project {project_id}; run `aes project blueprint` first", err=True)
            raise typer.Exit(3)
        blueprint = components["repository"].get_blueprint(blueprint_id)
        plan = components["project"].plan_generation(
            blueprint=blueprint,
            target_directory=Path(target) / project_id,
        )
        result = components["project"].generate(
            blueprint=blueprint,
            generation_plan=plan,
            approved=approved,
            dry_run=dry_run,
            git_init_approved=git_init,
            lock_service=components["lock"],
            audit_service=components["audit"],
        )
        _emit(result, as_json)


def _latest_blueprint_id(components: dict[str, Any], project_id: str) -> str | None:
    blueprints = components["repository"].list_blueprints(project_id)
    if blueprints:
        return blueprints[0]["blueprint_id"]
    return None


@project_app.command("accept")
def project_accept(
    project_id: str = typer.Argument(...),
    audit_ok: bool = typer.Option(False, "--audit-ok"),
    runtime_ok: bool = typer.Option(False, "--runtime-ok"),
    release_gate: str = typer.Option("ALLOW", "--release-gate"),
    reason: str = typer.Option("", "--reason"),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    with _errors():
        components = _migration_components()
        acceptance = components["repository"].list_intents(project_id)
        result = components["project"].accept_new_project(
            acceptance_id=f"ACC-{project_id[:8].upper()}",
            project_root=project_id,
            static_audit_ok=audit_ok,
            runtime_ok=runtime_ok,
            release_gate=release_gate,
            reason=reason,
        )
        _emit(result, as_json)


@project_app.command("decisions")
def project_decisions(
    project_id: str = typer.Argument(...),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    with _errors():
        components = _migration_components()
        _emit({"decisions": components["repository"].list_decisions(project_id)}, as_json)


@project_app.command("lock-update")
def project_lock_update(
    project_id: str = typer.Argument(...),
    target: str = typer.Option(".", "--target"),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    with _errors():
        components = _migration_components()
        latest = components["repository"].latest_lock(project_id)
        lock = components["lock"].build(project_id=project_id)
        diff = components["lock"].diff(latest, lock)
        components["lock"].write(Path(target) / project_id, lock)
        _emit({"lock": lock, "diff": diff}, as_json)


@project_app.command("baseline")
def project_baseline(
    path: str = typer.Argument(...),
    project_id: str = typer.Option("", "--project-id"),
    allow_dirty: bool = typer.Option(False, "--allow-dirty"),
    skip_runtime: bool = typer.Option(False, "--skip-runtime"),
    profiles: str = typer.Option("", "--profiles"),
    release: str = typer.Option("", "--release"),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    with _errors():
        components = _migration_components()
        baseline = components["baseline"].capture(
            project_path=path,
            project_id=project_id,
            profiles=[p.strip() for p in profiles.split(",") if p.strip()] or None,
            standard_release=release,
            allow_dirty=allow_dirty,
            run_runtime=not skip_runtime,
        )
        _emit(baseline, as_json)


@project_app.command("gaps")
def project_gaps(
    project_id: str = typer.Argument(...),
    baseline_id: str = typer.Option("", "--baseline-id"),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    with _errors():
        components = _migration_components()
        baseline = components["repository"].get_baseline(baseline_id) if baseline_id else components["repository"].latest_baseline(project_id)
        if baseline is None:
            typer.echo(f"no baseline for project {project_id}", err=True)
            raise typer.Exit(3)
        _emit(components["gaps"].build(project_id=project_id, baseline=baseline), as_json)


@project_app.command("gaps-inspect")
def project_gaps_inspect(
    gap_id: str = typer.Argument(...),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    with _errors():
        components = _migration_components()
        for project in {item["project_id"] for item in components["repository"].list_intents()}:
            for gap in components["repository"].list_gaps(project):
                if gap["gap_id"] == gap_id:
                    _emit(gap, as_json)
                    return
        typer.echo(f"gap {gap_id} not found", err=True)
        raise typer.Exit(3)


# ---------------------------------------------------------------- migrate


@migrate_app.command("plan")
def migrate_plan(
    project_id: str = typer.Argument(...),
    baseline_id: str = typer.Option("", "--baseline-id"),
    strategy: str = typer.Option("IN_PLACE_INCREMENTAL", "--strategy"),
    target_standard: str = typer.Option("", "--target-standard"),
    profiles: str = typer.Option("", "--profiles"),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    with _errors():
        components = _migration_components()
        baseline = components["repository"].get_baseline(baseline_id) if baseline_id else components["repository"].latest_baseline(project_id)
        if baseline is None:
            typer.echo(f"no baseline for project {project_id}", err=True)
            raise typer.Exit(3)
        gaps = components["repository"].list_gaps(project_id)
        if not gaps:
            matrix = components["gaps"].build(project_id=project_id, baseline=baseline)
            gaps = matrix["gaps"]
        plan = components["migration"].plan(
            project_id=project_id,
            baseline_id=baseline["baseline_id"],
            gaps=gaps,
            strategy=strategy,
            target_standard=target_standard,
            target_profiles=[p.strip() for p in profiles.split(",") if p.strip()] or None,
        )
        _emit(plan, as_json)


@migrate_app.command("inspect")
def migrate_inspect(
    plan_id: str = typer.Argument(...),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    with _errors():
        _emit(_migration_components()["migration"].inspect(plan_id), as_json)


@migrate_app.command("approve")
def migrate_approve(
    plan_id: str = typer.Argument(...),
    reason: str = typer.Option(..., "--reason"),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    with _errors():
        _emit(_migration_components()["migration"].approve(plan_id, reason=reason), as_json)


@migrate_app.command("stages")
def migrate_stages(
    plan_id: str = typer.Argument(...),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    with _errors():
        _emit({"stages": _migration_components()["migration"].stages(plan_id)}, as_json)


@migrate_app.command("stage-plan")
def migrate_stage_plan(
    stage_id: str = typer.Argument(...),
    project_root: str = typer.Option(..., "--project-root"),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    with _errors():
        _emit(_migration_components()["migration"].stage_plan(stage_id, project_root=project_root), as_json)


@migrate_app.command("stage-approve")
def migrate_stage_approve(
    stage_id: str = typer.Argument(...),
    reason: str = typer.Option(..., "--reason"),
    fingerprint: str = typer.Option("", "--fingerprint"),
    ttl_hours: int = typer.Option(24, "--ttl-hours"),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    with _errors():
        _emit(
            _migration_components()["migration"].stage_approve(
                stage_id,
                reason=reason,
                ttl_hours=ttl_hours,
                project_fingerprint=fingerprint,
            ),
            as_json,
        )


@migrate_app.command("stage-run")
def migrate_stage_run(
    stage_id: str = typer.Argument(...),
    approval_id: str = typer.Option(..., "--approval-id"),
    dry_run: bool = typer.Option(False, "--dry-run"),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    with _errors():
        _emit(
            _migration_components()["migration"].stage_run(
                stage_id, approval_id=approval_id, dry_run=dry_run
            ),
            as_json,
        )


@migrate_app.command("stage-status")
def migrate_stage_status(
    stage_id: str = typer.Argument(...),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    with _errors():
        stage = _migration_components()["repository"].get_stage(stage_id)
        _emit(stage, as_json)


@migrate_app.command("stage-verify")
def migrate_stage_verify(
    stage_id: str = typer.Argument(...),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    with _errors():
        _emit(_migration_components()["migration"].stage_verify(stage_id), as_json)


@migrate_app.command("stage-commit")
def migrate_stage_commit(
    stage_id: str = typer.Argument(...),
    approved: bool = typer.Option(False, "--approved"),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    with _errors():
        _emit(_migration_components()["migration"].stage_commit(stage_id, approved=approved), as_json)


@migrate_app.command("stage-rollback")
def migrate_stage_rollback(
    stage_id: str = typer.Argument(...),
    approved: bool = typer.Option(False, "--approved"),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    with _errors():
        _emit(_migration_components()["migration"].stage_rollback(stage_id, approved=approved), as_json)


@migrate_app.command("compare")
def migrate_compare(
    plan_id: str = typer.Argument(...),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    with _errors():
        _emit(_migration_components()["migration"].compare(plan_id), as_json)


@migrate_app.command("report")
def migrate_report(
    plan_id: str = typer.Argument(...),
    format: str = typer.Option("json", "--format", help="terminal|json|markdown|html"),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    with _errors():
        report = _migration_components()["migration"].report(plan_id)
        if format == "json":
            typer.echo(render_json(report))
        elif format == "markdown":
            typer.echo(render_markdown(report))
        elif format == "html":
            typer.echo(render_html(report))
        else:
            typer.echo(render_terminal(report))


@migrate_app.command("accept")
def migrate_accept(
    plan_id: str = typer.Argument(...),
    reason: str = typer.Option(..., "--reason"),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    with _errors():
        _emit(_migration_components()["migration"].accept(plan_id, reason=reason), as_json)


@migrate_app.command("cancel")
def migrate_cancel(
    plan_id: str = typer.Argument(...),
    reason: str = typer.Option(..., "--reason"),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    with _errors():
        _emit(_migration_components()["migration"].cancel(plan_id, reason=reason), as_json)


# ---------------------------------------------------------------- worktree


@worktree_app.command("list")
def worktree_list(
    plan_id: str = typer.Option("", "--plan"),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    with _errors():
        _emit({"worktrees": _migration_components()["worktrees"].list(plan_id)}, as_json)


@worktree_app.command("inspect")
def worktree_inspect(
    worktree_id: str = typer.Argument(...),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    with _errors():
        _emit(_migration_components()["worktrees"].inspect(worktree_id), as_json)


@worktree_app.command("cleanup")
def worktree_cleanup(
    worktree_id: str = typer.Argument(...),
    approved: bool = typer.Option(False, "--approved"),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    with _errors():
        _emit(_migration_components()["worktrees"].cleanup(worktree_id, approved=approved), as_json)


# ---------------------------------------------------------------- experience


@experience_app.command("distill")
def experience_distill(
    project_id: str = typer.Argument(...),
    baseline_id: str = typer.Option("", "--baseline-id"),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    with _errors():
        components = _migration_components()
        baseline = components["repository"].get_baseline(baseline_id) if baseline_id else components["repository"].latest_baseline(project_id)
        if baseline is None:
            typer.echo(f"no baseline for project {project_id}", err=True)
            raise typer.Exit(3)
        result = components["distill"].distill(
            project_id=project_id,
            baseline=baseline,
            change_sets=[],
            stage_results=[],
            comparisons=[],
            failures=[],
        )
        _emit(result, as_json)


@experience_app.command("candidates")
def experience_candidates(
    project_id: str = typer.Argument(""),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    with _errors():
        _emit(
            {"candidates": _migration_components()["distill"].candidates(project_id)},
            as_json,
        )
