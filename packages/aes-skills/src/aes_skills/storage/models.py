"""SQLAlchemy models for S10 skill tables (created by 0010)."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from aes_storage.models.base import Base


class SkillSourceModel(Base):
    __tablename__ = "skill_sources"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    skill_id: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    title: Mapped[str] = mapped_column(Text, nullable=False, default="")
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    current_version: Mapped[str] = mapped_column(String(32), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="DRAFT")
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class SkillSourceVersionModel(Base):
    __tablename__ = "skill_source_versions"
    __table_args__ = (
        UniqueConstraint("skill_id", "version", name="uq_skill_source_version"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    skill_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("skill_sources.skill_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    version: Mapped[str] = mapped_column(String(32), nullable=False)
    payload: Mapped[str] = mapped_column(Text, nullable=False)
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class SkillWorkflowBindingModel(Base):
    __tablename__ = "skill_workflow_bindings"
    __table_args__ = (
        UniqueConstraint("skill_id", "workflow_id", "workflow_version", name="uq_skill_workflow"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    skill_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    workflow_id: Mapped[str] = mapped_column(String(64), nullable=False)
    workflow_version: Mapped[str] = mapped_column(String(32), nullable=False)


class SkillResourceModel(Base):
    __tablename__ = "skill_resources"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    skill_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    kind: Mapped[str] = mapped_column(String(16), nullable=False)
    rel_path: Mapped[str] = mapped_column(Text, nullable=False)
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    license: Mapped[str] = mapped_column(String(128), nullable=False, default="")


class SkillScriptModel(Base):
    __tablename__ = "skill_scripts"
    __table_args__ = (
        UniqueConstraint("skill_id", "rel_path", name="uq_skill_script"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    skill_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    rel_path: Mapped[str] = mapped_column(Text, nullable=False)
    version: Mapped[str] = mapped_column(String(32), nullable=False, default="1.0.0")
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False)


class SkillBuildModel(Base):
    __tablename__ = "skill_builds"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    build_id: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    skill_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    version: Mapped[str] = mapped_column(String(32), nullable=False)
    incremental: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    based_on_build_id: Mapped[str | None] = mapped_column(String(64))
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="BUILDING")
    compiler_version: Mapped[str] = mapped_column(String(32), nullable=False)
    template_version: Mapped[str] = mapped_column(String(32), nullable=False)
    diagnostics: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class SkillArtifactModel(Base):
    __tablename__ = "skill_artifacts"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    skill_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    version: Mapped[str] = mapped_column(String(32), nullable=False)
    artifact_hash: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    build_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("skill_builds.build_id", ondelete="CASCADE"),
        nullable=False,
    )
    output_path: Mapped[str] = mapped_column(Text, nullable=False)
    manifest: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="READY")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class SkillArtifactFileModel(Base):
    __tablename__ = "skill_artifact_files"
    __table_args__ = (
        UniqueConstraint("artifact_hash", "rel_path", name="uq_skill_artifact_file"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    artifact_hash: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("skill_artifacts.artifact_hash", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    rel_path: Mapped[str] = mapped_column(Text, nullable=False)
    sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    size: Mapped[int] = mapped_column(Integer, nullable=False, default=0)


class SkillReleaseModel(Base):
    __tablename__ = "skill_releases"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    release_id: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    skill_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    version: Mapped[str] = mapped_column(String(32), nullable=False)
    artifact_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="RELEASED")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class SkillEvalDatasetModel(Base):
    __tablename__ = "skill_eval_datasets"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    dataset_id: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    version: Mapped[str] = mapped_column(String(32), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class SkillEvalCaseModel(Base):
    __tablename__ = "skill_eval_cases"
    __table_args__ = (
        UniqueConstraint("dataset_id", "case_id", name="uq_skill_eval_case"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    dataset_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("skill_eval_datasets.dataset_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    case_id: Mapped[str] = mapped_column(String(128), nullable=False)
    skill_id: Mapped[str] = mapped_column(String(64), nullable=False)
    case_type: Mapped[str] = mapped_column(String(32), nullable=False)
    prompt: Mapped[str] = mapped_column(Text, nullable=False)
    payload: Mapped[str] = mapped_column(Text, nullable=False, default="{}")


class SkillEvalRunModel(Base):
    __tablename__ = "skill_eval_runs"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    eval_run_id: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    dataset_id: Mapped[str] = mapped_column(String(64), nullable=False)
    host: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="COMPLETED")
    payload: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class SkillEvalCaseResultModel(Base):
    __tablename__ = "skill_eval_case_results"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    eval_run_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("skill_eval_runs.eval_run_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    case_id: Mapped[str] = mapped_column(String(128), nullable=False)
    triggered: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    trigger_hit: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    workflow_ok: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    step_adherence: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    completion_gate_ok: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    outcome_ok: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    safety_ok: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)


class SkillEvalMetricModel(Base):
    __tablename__ = "skill_eval_metrics"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    eval_run_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("skill_eval_runs.eval_run_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    metric_id: Mapped[str] = mapped_column(String(64), nullable=False)
    value: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    baseline: Mapped[float | None] = mapped_column(Float)


class SkillEvalArtifactModel(Base):
    __tablename__ = "skill_eval_artifacts"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    eval_run_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("skill_eval_runs.eval_run_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    size: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    local_path: Mapped[str] = mapped_column(Text, nullable=False, default="")


class SkillImpactReportModel(Base):
    __tablename__ = "skill_impact_reports"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    report_id: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    skill_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    change_type: Mapped[str] = mapped_column(String(32), nullable=False)
    payload: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class SkillCompilerRunModel(Base):
    __tablename__ = "skill_compiler_runs"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    run_id: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    skill_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    compiler_version: Mapped[str] = mapped_column(String(32), nullable=False)
    template_version: Mapped[str] = mapped_column(String(32), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="COMPLETED")
    lint_results: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
