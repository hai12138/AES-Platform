"""Persistence for skills."""

from __future__ import annotations

import json
from datetime import datetime
from typing import Any

from sqlalchemy import select

from aes_skills.model.types import SkillArtifact, SkillSource
from aes_skills.storage.models import (
    SkillArtifactFileModel,
    SkillArtifactModel,
    SkillBuildModel,
    SkillCompilerRunModel,
    SkillEvalCaseModel,
    SkillEvalCaseResultModel,
    SkillEvalDatasetModel,
    SkillEvalMetricModel,
    SkillEvalRunModel,
    SkillImpactReportModel,
    SkillReleaseModel,
    SkillSourceModel,
    SkillSourceVersionModel,
    SkillWorkflowBindingModel,
)
from aes_skills.util import stable_hash
from aes_storage.engine import StorageHandle


def _now() -> datetime:
    return datetime.now().astimezone().replace(tzinfo=None)


def _dumps(data: Any) -> str:
    return json.dumps(data, ensure_ascii=False, sort_keys=True)


def _loads(value: str | None, default: Any) -> Any:
    if not value:
        return default
    try:
        return json.loads(value)
    except json.JSONDecodeError:
        return default


class SkillRepository:
    def __init__(self, handle: StorageHandle) -> None:
        self.handle = handle

    def upsert_source(self, source: SkillSource) -> None:
        with self.handle.session() as session:
            row = session.get(SkillSourceModel, source.skill_id)
            now = _now()
            if row is None:
                session.add(
                    SkillSourceModel(
                        id=source.skill_id,
                        skill_id=source.skill_id,
                        name=source.name,
                        title=source.title,
                        description=source.description,
                        current_version=source.version,
                        status=source.status.value,
                        content_hash=source.content_hash,
                        created_at=now,
                        updated_at=now,
                    )
                )
            else:
                row.name = source.name
                row.title = source.title
                row.description = source.description
                row.current_version = source.version
                row.status = source.status.value
                row.content_hash = source.content_hash
                row.updated_at = now
            session.flush()
            version_row = session.scalar(
                select(SkillSourceVersionModel).where(
                    SkillSourceVersionModel.skill_id == source.skill_id,
                    SkillSourceVersionModel.version == source.version,
                )
            )
            if version_row is None:
                session.add(
                    SkillSourceVersionModel(
                        id=f"sv-{source.skill_id}-{source.version}",
                        skill_id=source.skill_id,
                        version=source.version,
                        payload=_dumps(source.to_dict()),
                        content_hash=source.content_hash,
                        created_at=now,
                    )
                )
            if source.workflow_id:
                binding_id = stable_hash(
                    "swb", source.skill_id, source.workflow_id,
                    source.workflow_version, length=24,
                )
                existing_binding = session.get(SkillWorkflowBindingModel, binding_id)
                if existing_binding is None:
                    session.add(
                        SkillWorkflowBindingModel(
                            id=binding_id,
                            skill_id=source.skill_id,
                            workflow_id=source.workflow_id,
                            workflow_version=source.workflow_version,
                        )
                    )

    def get_source(self, skill_id: str, version: str = "") -> dict[str, Any] | None:
        with self.handle.session() as session:
            row = session.get(SkillSourceModel, skill_id)
            if row is None:
                return None
            version = version or row.current_version
            version_row = session.scalar(
                select(SkillSourceVersionModel).where(
                    SkillSourceVersionModel.skill_id == skill_id,
                    SkillSourceVersionModel.version == version,
                )
            )
            if version_row is None:
                return None
            return _loads(version_row.payload, {})

    def list_sources(self) -> list[dict[str, Any]]:
        with self.handle.session() as session:
            rows = session.scalars(
                select(SkillSourceModel).order_by(SkillSourceModel.skill_id)
            ).all()
            return [
                {
                    "skill_id": row.skill_id,
                    "name": row.name,
                    "current_version": row.current_version,
                    "status": row.status,
                    "content_hash": row.content_hash,
                }
                for row in rows
            ]

    def set_source_status(self, skill_id: str, status: str) -> None:
        with self.handle.session() as session:
            row = session.get(SkillSourceModel, skill_id)
            if row is not None:
                row.status = status
                row.updated_at = _now()

    def save_build(self, build: dict[str, Any]) -> None:
        with self.handle.session() as session:
            existing = session.get(SkillBuildModel, build["build_id"])
            if existing is None:
                session.add(
                    SkillBuildModel(
                        id=build["build_id"],
                        build_id=build["build_id"],
                        skill_id=build["skill_id"],
                        version=build["version"],
                        incremental=build.get("incremental", False),
                        based_on_build_id=build.get("based_on_build_id"),
                        status=build.get("status", "COMPLETED"),
                        compiler_version=build["compiler_version"],
                        template_version=build["template_version"],
                        diagnostics=_dumps(build.get("diagnostics", [])),
                        created_at=_now(),
                    )
                )

    def save_artifact(self, artifact: SkillArtifact, *, output_path: str) -> None:
        with self.handle.session() as session:
            existing = session.get(SkillArtifactModel, artifact.artifact_hash)
            if existing is not None:
                return  # immutable artifact
            session.add(
                SkillArtifactModel(
                    id=artifact.artifact_hash,
                    skill_id=artifact.skill_id,
                    version=artifact.version,
                    artifact_hash=artifact.artifact_hash,
                    build_id=artifact.build_id,
                    output_path=output_path,
                    manifest=_dumps(artifact.manifest),
                    status="READY",
                    created_at=_now(),
                )
            )
            session.flush()
            for rel, digest in artifact.files.items():
                session.add(
                    SkillArtifactFileModel(
                        id=stable_hash(
                            "saf", artifact.artifact_hash, rel, length=24
                        ),
                        artifact_hash=artifact.artifact_hash,
                        rel_path=rel,
                        sha256=digest,
                        size=0,
                    )
                )

    def latest_artifact(self, skill_id: str) -> dict[str, Any] | None:
        with self.handle.session() as session:
            row = session.scalar(
                select(SkillArtifactModel)
                .where(SkillArtifactModel.skill_id == skill_id)
                .order_by(SkillArtifactModel.created_at.desc())
            )
            if row is None:
                return None
            return {
                "skill_id": row.skill_id,
                "version": row.version,
                "artifact_hash": row.artifact_hash,
                "build_id": row.build_id,
                "output_path": row.output_path,
                "manifest": _loads(row.manifest, {}),
                "status": row.status,
            }

    def save_release(self, release: dict[str, Any]) -> None:
        with self.handle.session() as session:
            session.add(
                SkillReleaseModel(
                    id=release["release_id"],
                    release_id=release["release_id"],
                    skill_id=release["skill_id"],
                    version=release["version"],
                    artifact_hash=release["artifact_hash"],
                    status="RELEASED",
                    created_at=_now(),
                )
            )

    def save_eval_run(self, run: dict[str, Any]) -> None:
        with self.handle.session() as session:
            existing = session.get(SkillEvalRunModel, run["eval_run_id"])
            if existing is not None:
                return
            session.add(
                SkillEvalRunModel(
                    id=run["eval_run_id"],
                    eval_run_id=run["eval_run_id"],
                    dataset_id=run["dataset_id"],
                    host=run["host"],
                    status="COMPLETED",
                    payload=_dumps(run),
                    created_at=_now(),
                )
            )
            session.flush()
            for result in run.get("results", []):
                session.add(
                    SkillEvalCaseResultModel(
                        id=stable_hash(
                            "secr", run["eval_run_id"], result["case_id"], length=24
                        ),
                        eval_run_id=run["eval_run_id"],
                        case_id=result["case_id"],
                        triggered=result["triggered"],
                        trigger_hit=result["trigger_hit"],
                        workflow_ok=result["workflow_ok"],
                        step_adherence=result["step_adherence"],
                        completion_gate_ok=result["completion_gate_ok"],
                        outcome_ok=result["outcome_ok"],
                        safety_ok=result["safety_ok"],
                    )
                )
            for metric_id, value in (run.get("metrics") or {}).items():
                session.add(
                    SkillEvalMetricModel(
                        id=stable_hash("sem", run["eval_run_id"], metric_id, length=24),
                        eval_run_id=run["eval_run_id"],
                        metric_id=metric_id,
                        value=float(value),
                        baseline=None,
                    )
                )

    def save_impact(self, report: dict[str, Any]) -> None:
        with self.handle.session() as session:
            session.add(
                SkillImpactReportModel(
                    id=report["report_id"],
                    report_id=report["report_id"],
                    skill_id=report["skill_id"],
                    change_type=report["change_type"],
                    payload=_dumps(report),
                    created_at=_now(),
                )
            )

    def save_compiler_run(self, run: dict[str, Any]) -> None:
        with self.handle.session() as session:
            existing = session.get(SkillCompilerRunModel, run["run_id"])
            if existing is None:
                session.add(
                    SkillCompilerRunModel(
                        id=run["run_id"],
                        run_id=run["run_id"],
                        skill_id=run["skill_id"],
                        compiler_version=run["compiler_version"],
                        template_version=run["template_version"],
                        status=run["status"],
                        lint_results=_dumps(run.get("lint_results", [])),
                        created_at=_now(),
                    )
                )
