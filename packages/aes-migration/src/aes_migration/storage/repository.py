"""MigrationRepository: persistence for S12 project/migration records."""

from __future__ import annotations

import json
import uuid
from datetime import datetime
from typing import Any

from aes_storage.engine import StorageHandle
from sqlalchemy import select

from aes_migration.storage.models import (
    ExperienceCandidateModel,
    MigrationChangeModel,
    MigrationChangeSetModel,
    MigrationCommitModel,
    MigrationComparisonModel,
    MigrationDiagnosticModel,
    MigrationExecutorRunModel,
    MigrationGateResultModel,
    MigrationPlanModel,
    MigrationPlanVersionModel,
    MigrationRollbackModel,
    MigrationStageApprovalModel,
    MigrationStageDependencyModel,
    MigrationStageModel,
    MigrationStageResultModel,
    MigrationTestPlanModel,
    MigrationTestRunModel,
    MigrationWorktreeModel,
    ProjectAcceptanceRunModel,
    ProjectArchitectureDecisionModel,
    ProjectBaselineModel,
    ProjectBlueprintModel,
    ProjectBlueprintVersionModel,
    ProjectGapMatrixModel,
    ProjectGapModel,
    ProjectGenerationPlanModel,
    ProjectGenerationRunModel,
    ProjectIntentModel,
    ProjectIntentVersionModel,
    ProjectLockVersionModel,
    ProjectTemplateRegistryModel,
    ProjectTemplateVersionModel,
)


def _now() -> datetime:
    return datetime.now().astimezone().replace(tzinfo=None)


def _new_id(prefix: str) -> str:
    return f"{prefix}-" + uuid.uuid4().hex[:12].upper()


class MigrationRepository:
    def __init__(self, handle: StorageHandle) -> None:
        self.handle = handle

    # ---- intents ----------------------------------------------------------
    def save_intent(self, intent: dict[str, Any], *, payload: dict[str, Any], version: str) -> str:
        intent_id = intent["intent_id"]
        with self.handle.session_factory() as session:
            existing = session.execute(
                select(ProjectIntentModel).where(ProjectIntentModel.intent_id == intent_id)
            ).scalar_one_or_none()
            if existing is None:
                session.add(
                    ProjectIntentModel(
                        id=_new_id("PINT"),
                        intent_id=intent_id,
                        project_id=intent["project_id"],
                        current_version=version,
                        project_type=intent["project_type"],
                        status=intent.get("status", "DRAFT"),
                        content_hash=intent["content_hash"],
                        created_at=_now(),
                        updated_at=_now(),
                    )
                )
                session.commit()
            else:
                existing.current_version = version
                existing.status = intent.get("status", existing.status)
                existing.content_hash = intent["content_hash"]
                existing.updated_at = _now()
                session.commit()
            existing_version = session.execute(
                select(ProjectIntentVersionModel).where(
                    ProjectIntentVersionModel.intent_id == intent_id,
                    ProjectIntentVersionModel.version == version,
                )
            ).scalar_one_or_none()
            if existing_version is None:
                session.add(
                    ProjectIntentVersionModel(
                        id=_new_id("PIV"),
                        intent_id=intent_id,
                        version=version,
                        payload=json.dumps(payload, ensure_ascii=False, default=str),
                        content_hash=intent["content_hash"],
                        created_at=_now(),
                    )
                )
            else:
                existing_version.payload = json.dumps(payload, ensure_ascii=False, default=str)
                existing_version.content_hash = intent["content_hash"]
            session.commit()
        return intent_id

    def get_intent(self, intent_id: str) -> dict[str, Any] | None:
        with self.handle.session_factory() as session:
            row = session.execute(
                select(ProjectIntentModel).where(ProjectIntentModel.intent_id == intent_id)
            ).scalar_one_or_none()
            if row is None:
                return None
            version_row = session.execute(
                select(ProjectIntentVersionModel)
                .where(
                    ProjectIntentVersionModel.intent_id == intent_id,
                    ProjectIntentVersionModel.version == row.current_version,
                )
            ).scalar_one_or_none()
            payload = json.loads(version_row.payload) if version_row else {}
            payload["status"] = row.status
            return payload

    def list_intents(self, project_id: str = "") -> list[dict[str, Any]]:
        with self.handle.session_factory() as session:
            query = select(ProjectIntentModel)
            if project_id:
                query = query.where(ProjectIntentModel.project_id == project_id)
            rows = session.execute(query).scalars().all()
            return [
                {
                    "intent_id": row.intent_id,
                    "project_id": row.project_id,
                    "current_version": row.current_version,
                    "project_type": row.project_type,
                    "status": row.status,
                    "content_hash": row.content_hash,
                }
                for row in rows
            ]

    # ---- blueprints -------------------------------------------------------
    def save_blueprint(
        self,
        blueprint: dict[str, Any],
        *,
        payload: dict[str, Any],
        version: str,
        project_id: str = "",
    ) -> None:
        blueprint_id = blueprint["blueprint_id"]
        project = project_id or blueprint.get("project_id", "") or blueprint["project_intent"]
        with self.handle.session_factory() as session:
            existing = session.execute(
                select(ProjectBlueprintModel).where(
                    ProjectBlueprintModel.blueprint_id == blueprint_id
                )
            ).scalar_one_or_none()
            if existing is None:
                session.add(
                    ProjectBlueprintModel(
                        id=_new_id("PB"),
                        blueprint_id=blueprint_id,
                        project_id=project,
                        intent_id=blueprint["project_intent"],
                        current_version=version,
                        status=blueprint.get("status", "DRAFT"),
                        content_hash=blueprint["content_hash"],
                        created_at=_now(),
                        updated_at=_now(),
                    )
                )
                session.commit()
            else:
                existing.current_version = version
                existing.status = blueprint.get("status", existing.status)
                existing.content_hash = blueprint["content_hash"]
                existing.updated_at = _now()
                session.commit()
            existing_version = session.execute(
                select(ProjectBlueprintVersionModel).where(
                    ProjectBlueprintVersionModel.blueprint_id == blueprint_id,
                    ProjectBlueprintVersionModel.version == version,
                )
            ).scalar_one_or_none()
            if existing_version is None:
                session.add(
                    ProjectBlueprintVersionModel(
                        id=_new_id("PBV"),
                        blueprint_id=blueprint_id,
                        version=version,
                        payload=json.dumps(payload, ensure_ascii=False, default=str),
                        content_hash=blueprint["content_hash"],
                        created_at=_now(),
                    )
                )
            else:
                existing_version.payload = json.dumps(payload, ensure_ascii=False, default=str)
                existing_version.content_hash = blueprint["content_hash"]
            session.commit()

    def list_blueprints(self, project_id: str = "") -> list[dict[str, Any]]:
        with self.handle.session_factory() as session:
            query = select(ProjectBlueprintModel)
            if project_id:
                query = query.where(ProjectBlueprintModel.project_id == project_id)
            rows = session.execute(query.order_by(ProjectBlueprintModel.created_at.desc())).scalars().all()
            return [
                {
                    "blueprint_id": row.blueprint_id,
                    "project_id": row.project_id,
                    "intent_id": row.intent_id,
                    "current_version": row.current_version,
                    "status": row.status,
                }
                for row in rows
            ]

    def get_blueprint(self, blueprint_id: str) -> dict[str, Any] | None:
        with self.handle.session_factory() as session:
            row = session.execute(
                select(ProjectBlueprintModel).where(
                    ProjectBlueprintModel.blueprint_id == blueprint_id
                )
            ).scalar_one_or_none()
            if row is None:
                return None
            version_row = session.execute(
                select(ProjectBlueprintVersionModel)
                .where(
                    ProjectBlueprintVersionModel.blueprint_id == blueprint_id,
                    ProjectBlueprintVersionModel.version == row.current_version,
                )
            ).scalar_one_or_none()
            payload = json.loads(version_row.payload) if version_row else {}
            payload["status"] = row.status
            return payload

    # ---- architecture decisions -------------------------------------------
    def save_decision(self, decision: dict[str, Any]) -> None:
        with self.handle.session_factory() as session:
            session.add(
                ProjectArchitectureDecisionModel(
                    id=_new_id("PAD"),
                    decision_id=decision["decision_id"],
                    project_id=decision["project_id"],
                    title=decision["title"],
                    status=decision["status"],
                    payload=json.dumps(decision, ensure_ascii=False, default=str),
                    content_hash=decision["content_hash"],
                    created_at=_now(),
                )
            )
            session.commit()

    def list_decisions(self, project_id: str) -> list[dict[str, Any]]:
        with self.handle.session_factory() as session:
            rows = session.execute(
                select(ProjectArchitectureDecisionModel)
                .where(ProjectArchitectureDecisionModel.project_id == project_id)
                .order_by(ProjectArchitectureDecisionModel.created_at)
            ).scalars().all()
            return [json.loads(row.payload) for row in rows]

    # ---- templates --------------------------------------------------------
    def save_template(self, template_id: str, version: str, payload: dict[str, Any]) -> None:
        with self.handle.session_factory() as session:
            existing = session.execute(
                select(ProjectTemplateRegistryModel).where(
                    ProjectTemplateRegistryModel.template_id == template_id
                )
            ).scalar_one_or_none()
            if existing is None:
                session.add(
                    ProjectTemplateRegistryModel(
                        id=_new_id("PTR"),
                        template_id=template_id,
                        current_version=version,
                        supported_profiles=json.dumps(payload.get("supported_profiles", [])),
                        content_hash=payload.get("content_hash", ""),
                        created_at=_now(),
                    )
                )
                session.commit()
            else:
                existing.current_version = version
                existing.supported_profiles = json.dumps(payload.get("supported_profiles", []))
                existing.content_hash = payload.get("content_hash", "")
                session.commit()
            existing_version = session.execute(
                select(ProjectTemplateVersionModel).where(
                    ProjectTemplateVersionModel.template_id == template_id,
                    ProjectTemplateVersionModel.version == version,
                )
            ).scalar_one_or_none()
            if existing_version is None:
                session.add(
                    ProjectTemplateVersionModel(
                        id=_new_id("PTV"),
                        template_id=template_id,
                        version=version,
                        payload=json.dumps(payload, ensure_ascii=False, default=str),
                        content_hash=payload.get("content_hash", ""),
                        created_at=_now(),
                    )
                )
            else:
                existing_version.payload = json.dumps(payload, ensure_ascii=False, default=str)
                existing_version.content_hash = payload.get("content_hash", "")
            session.commit()

    def list_templates(self) -> list[dict[str, Any]]:
        with self.handle.session_factory() as session:
            rows = session.execute(
                select(ProjectTemplateRegistryModel).order_by(ProjectTemplateRegistryModel.template_id)
            ).scalars().all()
            return [
                {
                    "template_id": row.template_id,
                    "current_version": row.current_version,
                    "supported_profiles": json.loads(row.supported_profiles),
                    "content_hash": row.content_hash,
                }
                for row in rows
            ]

    # ---- generation -------------------------------------------------------
    def save_generation_plan(self, plan: dict[str, Any]) -> None:
        with self.handle.session_factory() as session:
            session.add(
                ProjectGenerationPlanModel(
                    id=_new_id("PGP"),
                    generation_plan_id=plan["generation_plan_id"],
                    project_id=plan["project_id"],
                    blueprint_id=plan["blueprint_id"],
                    target_directory=plan["target_directory"],
                    payload=json.dumps(plan, ensure_ascii=False, default=str),
                    immutable=True,
                    created_at=_now(),
                )
            )
            session.commit()

    def get_generation_plan(self, plan_id: str) -> dict[str, Any] | None:
        with self.handle.session_factory() as session:
            row = session.execute(
                select(ProjectGenerationPlanModel).where(
                    ProjectGenerationPlanModel.generation_plan_id == plan_id
                )
            ).scalar_one_or_none()
            return json.loads(row.payload) if row else None

    def save_generation_run(self, run: dict[str, Any]) -> None:
        with self.handle.session_factory() as session:
            session.add(
                ProjectGenerationRunModel(
                    id=_new_id("PGR"),
                    run_id=run["run_id"],
                    generation_plan_id=run["generation_plan_id"],
                    status=run.get("status", "PENDING"),
                    payload=json.dumps(run.get("payload", {}), ensure_ascii=False, default=str),
                    created_at=_now(),
                )
            )
            session.commit()

    # ---- baselines --------------------------------------------------------
    def save_baseline(self, baseline: dict[str, Any]) -> None:
        with self.handle.session_factory() as session:
            session.add(
                ProjectBaselineModel(
                    id=_new_id("PBL"),
                    baseline_id=baseline["baseline_id"],
                    project_id=baseline["project_id"],
                    project_path=baseline["project_path"],
                    project_fingerprint=baseline["project_fingerprint"],
                    payload=json.dumps(baseline, ensure_ascii=False, default=str),
                    immutable=True,
                    created_at=_now(),
                )
            )
            session.commit()

    def get_baseline(self, baseline_id: str) -> dict[str, Any] | None:
        with self.handle.session_factory() as session:
            row = session.execute(
                select(ProjectBaselineModel).where(
                    ProjectBaselineModel.baseline_id == baseline_id
                )
            ).scalar_one_or_none()
            return json.loads(row.payload) if row else None

    def latest_baseline(self, project_id: str) -> dict[str, Any] | None:
        with self.handle.session_factory() as session:
            row = session.execute(
                select(ProjectBaselineModel)
                .where(ProjectBaselineModel.project_id == project_id)
                .order_by(ProjectBaselineModel.created_at.desc())
            ).scalars().first()
            return json.loads(row.payload) if row else None

    # ---- gaps -------------------------------------------------------------
    def save_gap_matrix(self, matrix: dict[str, Any], gaps: list[dict[str, Any]]) -> None:
        with self.handle.session_factory() as session:
            existing_gaps = session.execute(
                select(ProjectGapModel).where(ProjectGapModel.project_id == matrix["project_id"])
            ).scalars().all()
            for gap_row in existing_gaps:
                session.delete(gap_row)
            session.add(
                ProjectGapMatrixModel(
                    id=_new_id("PGM"),
                    matrix_id=matrix["matrix_id"],
                    project_id=matrix["project_id"],
                    baseline_id=matrix["baseline_id"],
                    payload=json.dumps(matrix, ensure_ascii=False, default=str),
                    immutable=True,
                    created_at=_now(),
                )
            )
            session.commit()
            for gap in gaps:
                session.add(
                    ProjectGapModel(
                        id=_new_id("PG"),
                        gap_id=gap["gap_id"],
                        matrix_id=matrix["matrix_id"],
                        project_id=matrix["project_id"],
                        baseline_id=matrix["baseline_id"],
                        rule_id=gap["rule_id"],
                        rule_version=gap["rule_version"],
                        status=gap["status"],
                        severity=gap["severity"],
                        payload=json.dumps(gap, ensure_ascii=False, default=str),
                    )
                )
            session.commit()

    def list_gaps(self, project_id: str) -> list[dict[str, Any]]:
        with self.handle.session_factory() as session:
            rows = session.execute(
                select(ProjectGapModel)
                .where(ProjectGapModel.project_id == project_id)
                .order_by(ProjectGapModel.rule_id)
            ).scalars().all()
            return [json.loads(row.payload) for row in rows]

    # ---- migration plans --------------------------------------------------
    def save_migration_plan(self, plan: dict[str, Any], *, payload: dict[str, Any], version: str) -> None:
        plan_id = plan["migration_plan_id"]
        with self.handle.session_factory() as session:
            existing = session.execute(
                select(MigrationPlanModel).where(MigrationPlanModel.migration_plan_id == plan_id)
            ).scalar_one_or_none()
            if existing is None:
                session.add(
                    MigrationPlanModel(
                        id=_new_id("MP"),
                        migration_plan_id=plan_id,
                        project_id=plan["project_id"],
                        baseline_id=plan["baseline_id"],
                        current_version=version,
                        status=plan.get("status", "DRAFT"),
                        content_hash=plan["content_hash"],
                        created_at=_now(),
                        updated_at=_now(),
                    )
                )
                session.commit()
            else:
                existing.current_version = version
                existing.status = plan.get("status", existing.status)
                existing.content_hash = plan["content_hash"]
                existing.updated_at = _now()
                session.commit()
            existing_version = session.execute(
                select(MigrationPlanVersionModel).where(
                    MigrationPlanVersionModel.migration_plan_id == plan_id,
                    MigrationPlanVersionModel.version == version,
                )
            ).scalar_one_or_none()
            if existing_version is None:
                session.add(
                    MigrationPlanVersionModel(
                        id=_new_id("MPV"),
                        migration_plan_id=plan_id,
                        version=version,
                        payload=json.dumps(payload, ensure_ascii=False, default=str),
                        content_hash=plan["content_hash"],
                        created_at=_now(),
                    )
                )
            else:
                existing_version.payload = json.dumps(payload, ensure_ascii=False, default=str)
                existing_version.content_hash = plan["content_hash"]
            session.commit()

    def get_migration_plan(self, plan_id: str) -> dict[str, Any] | None:
        with self.handle.session_factory() as session:
            row = session.execute(
                select(MigrationPlanModel).where(MigrationPlanModel.migration_plan_id == plan_id)
            ).scalar_one_or_none()
            if row is None:
                return None
            version_row = session.execute(
                select(MigrationPlanVersionModel)
                .where(
                    MigrationPlanVersionModel.migration_plan_id == plan_id,
                    MigrationPlanVersionModel.version == row.current_version,
                )
            ).scalar_one_or_none()
            payload = json.loads(version_row.payload) if version_row else {}
            payload["status"] = row.status
            return payload

    # ---- stages -----------------------------------------------------------
    def save_stage(self, stage: dict[str, Any], *, plan_id: str) -> None:
        with self.handle.session_factory() as session:
            existing = session.execute(
                select(MigrationStageModel).where(
                    MigrationStageModel.migration_plan_id == plan_id,
                    MigrationStageModel.stage_id == stage["stage_id"],
                )
            ).scalar_one_or_none()
            if existing is None:
                session.add(
                    MigrationStageModel(
                        id=_new_id("MST"),
                        stage_id=stage["stage_id"],
                        migration_plan_id=plan_id,
                        sequence=stage["sequence"],
                        title=stage["title"],
                        status=stage.get("status", "PLANNED"),
                        payload=json.dumps(stage, ensure_ascii=False, default=str),
                    )
                )
                for dep in stage.get("dependencies", []):
                    session.add(
                        MigrationStageDependencyModel(
                            id=_new_id("MSD"),
                            migration_plan_id=plan_id,
                            stage_id=stage["stage_id"],
                            depends_on=dep,
                        )
                    )
            else:
                existing.sequence = stage["sequence"]
                existing.title = stage["title"]
                existing.status = stage.get("status", existing.status)
                existing.payload = json.dumps(stage, ensure_ascii=False, default=str)
            session.commit()

    def update_stage_status(self, stage_id: str, status: str) -> None:
        with self.handle.session_factory() as session:
            row = session.execute(
                select(MigrationStageModel).where(MigrationStageModel.stage_id == stage_id)
            ).scalar_one_or_none()
            if row is not None:
                row.status = status
                session.commit()

    def get_stage(self, stage_id: str) -> dict[str, Any] | None:
        with self.handle.session_factory() as session:
            row = session.execute(
                select(MigrationStageModel).where(MigrationStageModel.stage_id == stage_id)
            ).scalar_one_or_none()
            if row is None:
                return None
            payload = json.loads(row.payload)
            payload["status"] = row.status
            return payload

    def list_stages(self, plan_id: str) -> list[dict[str, Any]]:
        with self.handle.session_factory() as session:
            rows = session.execute(
                select(MigrationStageModel)
                .where(MigrationStageModel.migration_plan_id == plan_id)
                .order_by(MigrationStageModel.sequence)
            ).scalars().all()
            return [{**json.loads(row.payload), "status": row.status} for row in rows]

    def get_stage_dependencies(self, plan_id: str, stage_id: str) -> list[str]:
        with self.handle.session_factory() as session:
            rows = session.execute(
                select(MigrationStageDependencyModel).where(
                    MigrationStageDependencyModel.migration_plan_id == plan_id,
                    MigrationStageDependencyModel.stage_id == stage_id,
                )
            ).scalars().all()
            return [row.depends_on for row in rows]

    # ---- approvals --------------------------------------------------------
    def save_stage_approval(self, approval: dict[str, Any]) -> None:
        with self.handle.session_factory() as session:
            session.add(
                MigrationStageApprovalModel(
                    id=_new_id("MSA"),
                    approval_id=approval["approval_id"],
                    stage_id=approval["stage_id"],
                    plan_version=approval["plan_version"],
                    project_fingerprint=approval["project_fingerprint"],
                    allowed_paths=json.dumps(approval.get("allowed_paths", [])),
                    decision=approval.get("decision", "PENDING"),
                    reason=approval.get("reason", ""),
                    expires_at=approval.get("expires_at"),
                    created_at=_now(),
                )
            )
            session.commit()

    def get_stage_approval(self, approval_id: str) -> dict[str, Any] | None:
        with self.handle.session_factory() as session:
            row = session.execute(
                select(MigrationStageApprovalModel).where(
                    MigrationStageApprovalModel.approval_id == approval_id
                )
            ).scalar_one_or_none()
            if row is None:
                return None
            return {
                "approval_id": row.approval_id,
                "stage_id": row.stage_id,
                "plan_version": row.plan_version,
                "project_fingerprint": row.project_fingerprint,
                "allowed_paths": json.loads(row.allowed_paths),
                "decision": row.decision,
                "reason": row.reason,
                "expires_at": row.expires_at.isoformat() if row.expires_at else "",
            }

    # ---- worktrees --------------------------------------------------------
    def save_worktree(self, worktree: dict[str, Any]) -> None:
        with self.handle.session_factory() as session:
            session.add(
                MigrationWorktreeModel(
                    id=_new_id("MWT"),
                    worktree_id=worktree["worktree_id"],
                    migration_plan_id=worktree["migration_plan_id"],
                    branch=worktree["branch"],
                    path=worktree["path"],
                    status=worktree.get("status", "ACTIVE"),
                    created_at=_now(),
                )
            )
            session.commit()

    def list_worktrees(self, plan_id: str = "") -> list[dict[str, Any]]:
        with self.handle.session_factory() as session:
            query = select(MigrationWorktreeModel)
            if plan_id:
                query = query.where(MigrationWorktreeModel.migration_plan_id == plan_id)
            rows = session.execute(query).scalars().all()
            return [
                {
                    "worktree_id": row.worktree_id,
                    "migration_plan_id": row.migration_plan_id,
                    "branch": row.branch,
                    "path": row.path,
                    "status": row.status,
                }
                for row in rows
            ]

    # ---- change sets ------------------------------------------------------
    def save_change_set(self, change_set: dict[str, Any], changes: list[dict[str, Any]]) -> None:
        with self.handle.session_factory() as session:
            session.add(
                MigrationChangeSetModel(
                    id=_new_id("MCS"),
                    change_set_id=change_set["change_set_id"],
                    stage_id=change_set["stage_id"],
                    project_fingerprint=change_set["project_fingerprint"],
                    payload=json.dumps(change_set, ensure_ascii=False, default=str),
                    content_hash=change_set["content_hash"],
                    immutable=True,
                    created_at=_now(),
                )
            )
            session.commit()
            for change in changes:
                session.add(
                    MigrationChangeModel(
                        id=_new_id("MC"),
                        change_set_id=change_set["change_set_id"],
                        change_id=change["change_id"],
                        change_type=change["change_type"],
                        path=change["path"],
                        before_hash=change.get("before_hash", ""),
                        after_hash=change.get("after_hash", ""),
                        rule_ids=json.dumps(change.get("rule_ids", [])),
                        gap_ids=json.dumps(change.get("gap_ids", [])),
                        generator=change.get("generator", ""),
                    )
                )
            session.commit()

    def get_change_set(self, change_set_id: str) -> dict[str, Any] | None:
        with self.handle.session_factory() as session:
            row = session.execute(
                select(MigrationChangeSetModel).where(
                    MigrationChangeSetModel.change_set_id == change_set_id
                )
            ).scalar_one_or_none()
            if row is None:
                return None
            return json.loads(row.payload)

    def list_change_sets(self, stage_id: str) -> list[dict[str, Any]]:
        with self.handle.session_factory() as session:
            rows = session.execute(
                select(MigrationChangeSetModel).where(
                    MigrationChangeSetModel.stage_id == stage_id
                )
            ).scalars().all()
            return [json.loads(row.payload) for row in rows]

    # ---- executor / test / gate / result ---------------------------------
    def save_executor_run(self, run: dict[str, Any]) -> None:
        with self.handle.session_factory() as session:
            session.add(
                MigrationExecutorRunModel(
                    id=_new_id("MER"),
                    run_id=run["run_id"],
                    stage_id=run["stage_id"],
                    executor_id=run["executor_id"],
                    status=run.get("status", "COMPLETED"),
                    summary=json.dumps(run.get("summary", {}), ensure_ascii=False, default=str),
                    created_at=_now(),
                )
            )
            session.commit()

    def save_test_plan(self, plan: dict[str, Any]) -> None:
        with self.handle.session_factory() as session:
            session.add(
                MigrationTestPlanModel(
                    id=_new_id("MTP"),
                    test_plan_id=plan["test_plan_id"],
                    stage_id=plan["stage_id"],
                    payload=json.dumps(plan, ensure_ascii=False, default=str),
                    created_at=_now(),
                )
            )
            session.commit()

    def get_test_plan_for_stage(self, stage_id: str) -> str:
        with self.handle.session_factory() as session:
            row = session.execute(
                select(MigrationTestPlanModel)
                .where(MigrationTestPlanModel.stage_id == stage_id)
                .order_by(MigrationTestPlanModel.created_at.desc())
            ).scalars().first()
            return row.test_plan_id if row else ""

    def save_test_run(self, run: dict[str, Any]) -> None:
        with self.handle.session_factory() as session:
            session.add(
                MigrationTestRunModel(
                    id=_new_id("MTR"),
                    test_run_id=run["test_run_id"],
                    test_plan_id=run["test_plan_id"],
                    command=run["command"],
                    exit_code=run["exit_code"],
                    executed=run["executed"],
                    output_summary=run.get("output_summary", ""),
                    created_at=_now(),
                )
            )
            session.commit()

    def list_test_runs(self, test_plan_id: str) -> list[dict[str, Any]]:
        with self.handle.session_factory() as session:
            rows = session.execute(
                select(MigrationTestRunModel)
                .where(MigrationTestRunModel.test_plan_id == test_plan_id)
                .order_by(MigrationTestRunModel.created_at)
            ).scalars().all()
            return [
                {
                    "test_run_id": row.test_run_id,
                    "test_plan_id": row.test_plan_id,
                    "command": row.command,
                    "exit_code": row.exit_code,
                    "executed": row.executed,
                    "output_summary": row.output_summary,
                }
                for row in rows
            ]

    def save_gate_results(self, stage_id: str, results: list[dict[str, Any]]) -> None:
        with self.handle.session_factory() as session:
            for result in results:
                session.add(
                    MigrationGateResultModel(
                        id=_new_id("MGR"),
                        stage_id=stage_id,
                        gate_id=result["gate_id"],
                        result=result["result"],
                        detail=result.get("detail", ""),
                    )
                )
            session.commit()

    def save_stage_result(self, result: dict[str, Any]) -> None:
        with self.handle.session_factory() as session:
            session.add(
                MigrationStageResultModel(
                    id=_new_id("MSR"),
                    stage_result_id=result["stage_result_id"],
                    stage_id=result["stage_id"],
                    status=result["status"],
                    payload=json.dumps(result, ensure_ascii=False, default=str),
                    immutable=True,
                    created_at=_now(),
                )
            )
            session.commit()

    def save_comparison(self, comparison: dict[str, Any]) -> None:
        with self.handle.session_factory() as session:
            session.add(
                MigrationComparisonModel(
                    id=_new_id("MCP"),
                    comparison_id=comparison["comparison_id"],
                    migration_plan_id=comparison["migration_plan_id"],
                    payload=json.dumps(comparison, ensure_ascii=False, default=str),
                    created_at=_now(),
                )
            )
            session.commit()

    def save_rollback(self, rollback: dict[str, Any]) -> None:
        with self.handle.session_factory() as session:
            session.add(
                MigrationRollbackModel(
                    id=_new_id("MRB"),
                    rollback_id=rollback["rollback_id"],
                    stage_id=rollback["stage_id"],
                    rollback_type=rollback["rollback_type"],
                    result=rollback["result"],
                    payload=json.dumps(rollback.get("payload", {}), ensure_ascii=False, default=str),
                    created_at=_now(),
                )
            )
            session.commit()

    def save_commit(self, commit: dict[str, Any]) -> None:
        with self.handle.session_factory() as session:
            session.add(
                MigrationCommitModel(
                    id=_new_id("MCM"),
                    commit_id=commit["commit_id"],
                    stage_id=commit["stage_id"],
                    commit_sha=commit.get("commit_sha", ""),
                    message=commit.get("message", ""),
                    created_at=_now(),
                )
            )
            session.commit()

    # ---- acceptance / lock / experience / diagnostics ---------------------
    def save_acceptance(self, acceptance: dict[str, Any]) -> None:
        with self.handle.session_factory() as session:
            session.add(
                ProjectAcceptanceRunModel(
                    id=_new_id("PAC"),
                    acceptance_id=acceptance["acceptance_id"],
                    project_id=acceptance["project_id"],
                    acceptance_type=acceptance["acceptance_type"],
                    status=acceptance.get("status", "PENDING"),
                    payload=json.dumps(acceptance, ensure_ascii=False, default=str),
                    immutable=True,
                    created_at=_now(),
                )
            )
            session.commit()

    def update_acceptance(self, acceptance_id: str, *, status: str, payload: dict[str, Any]) -> bool:
        with self.handle.session_factory() as session:
            row = session.execute(
                select(ProjectAcceptanceRunModel).where(
                    ProjectAcceptanceRunModel.acceptance_id == acceptance_id
                )
            ).scalar_one_or_none()
            if row is None:
                return False
            row.status = status
            row.payload = json.dumps(payload, ensure_ascii=False, default=str)
            session.commit()
            return True

    def save_lock_version(self, lock: dict[str, Any], *, version: str) -> None:
        with self.handle.session_factory() as session:
            session.add(
                ProjectLockVersionModel(
                    id=_new_id("PLV"),
                    project_id=lock["project_id"],
                    version=version,
                    payload=json.dumps(lock, ensure_ascii=False, default=str),
                    content_hash=lock["content_hash"],
                    created_at=_now(),
                )
            )
            session.commit()

    def latest_lock(self, project_id: str) -> dict[str, Any] | None:
        with self.handle.session_factory() as session:
            row = session.execute(
                select(ProjectLockVersionModel)
                .where(ProjectLockVersionModel.project_id == project_id)
                .order_by(ProjectLockVersionModel.created_at.desc())
            ).scalars().first()
            return json.loads(row.payload) if row else None

    def save_experience_candidate(self, candidate: dict[str, Any]) -> None:
        with self.handle.session_factory() as session:
            session.add(
                ExperienceCandidateModel(
                    id=_new_id("EXP"),
                    candidate_id=candidate["candidate_id"],
                    project_id=candidate["project_id"],
                    title=candidate["title"],
                    status=candidate.get("status", "REVIEW_QUEUED"),
                    dedup_key=candidate.get("dedup_key", candidate["candidate_id"]),
                    payload=json.dumps(candidate, ensure_ascii=False, default=str),
                    created_at=_now(),
                )
            )
            session.commit()

    def list_experience_candidates(self, project_id: str = "") -> list[dict[str, Any]]:
        with self.handle.session_factory() as session:
            query = select(ExperienceCandidateModel)
            if project_id:
                query = query.where(ExperienceCandidateModel.project_id == project_id)
            rows = session.execute(query.order_by(ExperienceCandidateModel.created_at.desc())).scalars().all()
            return [json.loads(row.payload) for row in rows]

    def save_diagnostic(self, diagnostic: dict[str, Any]) -> None:
        with self.handle.session_factory() as session:
            session.add(
                MigrationDiagnosticModel(
                    id=_new_id("MDG"),
                    diagnostic_id=diagnostic["diagnostic_id"],
                    project_id=diagnostic["project_id"],
                    diagnostic_type=diagnostic["diagnostic_type"],
                    message=diagnostic.get("message", ""),
                    payload=json.dumps(diagnostic.get("payload", {}), ensure_ascii=False, default=str),
                    created_at=_now(),
                )
            )
            session.commit()
