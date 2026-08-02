"""Cross-domain retrieval projectors composed at the CLI layer.

The retrieval core lives in aes-knowledge and never imports the experiment or
standards packages (module-dependency DAG stays acyclic); concrete projectors
that read those domains are composed here, where every domain is available.
"""

from __future__ import annotations

import json
from typing import Any, Iterator

from sqlalchemy import select

from aes_knowledge.retrieval.model.enums import (
    AuthorityLevel,
    DocumentType,
)
from aes_knowledge.retrieval.model.types import DocumentProjection
from aes_knowledge.retrieval.projection import EntityProjector, build_projection
from aes_storage.engine import StorageHandle


def _loads(value: str | None, default: Any) -> Any:
    if not value:
        return default
    try:
        return json.loads(value)
    except json.JSONDecodeError:
        return default


class ExperimentProjector(EntityProjector):
    """L3: registered experiments from the S5 registry."""

    document_type = DocumentType.EXPERIMENT

    def __init__(self, handle: StorageHandle) -> None:
        from aes_experiments.storage.models import ExperimentModel

        self.handle = handle
        self.model = ExperimentModel

    def project_all(self) -> Iterator[DocumentProjection]:
        with self.handle.session() as session:
            rows = session.scalars(
                select(self.model).order_by(self.model.id)
            ).all()
        for row in rows:
            if row.registry_status in {"REJECTED", "ARCHIVED", "SUPERSEDED"}:
                continue
            body_parts = [
                f"类型: {row.experiment_type}",
                f"章节: {row.chapter}",
                f"登记状态: {row.registry_status}",
                f"准备状态: {row.preparation_status}",
            ]
            if row.upstream_declared_status:
                body_parts.append(f"上游声明状态: {row.upstream_declared_status}")
            if row.upstream_status_raw:
                body_parts.append(f"上游原文: {row.upstream_status_raw[:400]}")
            yield build_projection(
                document_type=DocumentType.EXPERIMENT,
                entity_id=row.id,
                entity_version="1",
                title=row.title,
                body="\n".join(body_parts),
                summary=row.chapter,
                keywords=[row.experiment_type, "实验", "experiment"],
                heading_path=row.chapter,
                category=row.experiment_type,
                status=row.registry_status,
                authority_level=AuthorityLevel.L3_EXPERIMENT_UNREVIEWED,
                source_snapshot=row.source_snapshot_id,
                source_blocks=self._source_blocks(row.id),
                language="",
                citation_text=row.title,
                meta={"experiment_id": row.id, "risk_level": row.risk_level},
            )

    def _source_blocks(self, experiment_id: str) -> list[str]:
        from aes_experiments.storage.models import ExperimentSourceModel

        with self.handle.session() as session:
            rows = session.scalars(
                select(ExperimentSourceModel.source_block_id).where(
                    ExperimentSourceModel.experiment_id == experiment_id
                )
            ).all()
            return list(rows)


class ExperimentResultProjector(EntityProjector):
    """L3/L4: experiment results (reviewed results rank higher)."""

    document_type = DocumentType.EXPERIMENT_RESULT

    def __init__(self, handle: StorageHandle) -> None:
        from aes_experiments.storage.models import ExperimentResultModel

        self.handle = handle
        self.model = ExperimentResultModel

    def project_all(self) -> Iterator[DocumentProjection]:
        with self.handle.session() as session:
            rows = session.scalars(
                select(self.model).order_by(self.model.id)
            ).all()
        for row in rows:
            reviewed = row.review_status not in {"", "NONE", "REVIEW_REQUIRED"}
            yield build_projection(
                document_type=DocumentType.EXPERIMENT_RESULT,
                entity_id=f"{row.experiment_id}:{row.id}",
                entity_version="1",
                title=f"实验结果 {row.experiment_id}",
                body=f"状态: {row.status}\n退出码: {row.exit_code}\n摘要: {row.summary[:500]}",
                summary=f"结果分类: {row.status}",
                keywords=[row.status, "实验结果", "experiment result"],
                heading_path=row.experiment_id,
                category=row.status,
                status=row.review_status or "NONE",
                authority_level=(
                    AuthorityLevel.L4_EXPERIMENT_REVIEWED
                    if reviewed
                    else AuthorityLevel.L3_EXPERIMENT_UNREVIEWED
                ),
                source_snapshot="",
                source_blocks=[],
                language="",
                citation_text=f"{row.experiment_id} 结果 {row.status}",
                meta={"experiment_id": row.experiment_id, "result_id": row.id},
            )


class RuleCandidateProjector(EntityProjector):
    """L5: rule candidates from the S6 registry."""

    document_type = DocumentType.RULE_CANDIDATE

    def __init__(self, handle: StorageHandle) -> None:
        from aes_standards.storage.models import RuleCandidateModel

        self.handle = handle
        self.model = RuleCandidateModel

    def project_all(self) -> Iterator[DocumentProjection]:
        with self.handle.session() as session:
            rows = session.scalars(
                select(self.model).order_by(self.model.id)
            ).all()
        for row in rows:
            requirements = _loads(row.requirements, [])
            prohibited = _loads(row.prohibited_behaviors, [])
            body_parts = [row.description or row.summary]
            if requirements:
                body_parts.append("要求: " + "；".join(requirements))
            if prohibited:
                body_parts.append("禁止: " + "；".join(prohibited))
            yield build_projection(
                document_type=DocumentType.RULE_CANDIDATE,
                entity_id=row.id,
                entity_version=str(row.version),
                title=row.title,
                body="\n".join(body_parts),
                summary=row.summary,
                keywords=[row.proposed_level, "候选规则", "rule candidate"],
                heading_path=row.domain,
                category=row.category,
                status=row.review_status,
                authority_level=AuthorityLevel.L5_RULE_CANDIDATE,
                source_snapshot="",
                source_blocks=_loads(row.source_knowledge, []),
                evidence_level=row.evidence_level,
                language="",
                citation_text=(row.summary or row.title)[:300],
                meta={"candidate_id": row.id, "proposed_level": row.proposed_level},
            )


class StandardRuleProjector(EntityProjector):
    """L6/L7: standard rules; status decides authority."""

    document_type = DocumentType.STANDARD_RULE

    def __init__(self, handle: StorageHandle) -> None:
        from aes_standards.storage.models import StandardRuleModel

        self.handle = handle
        self.model = StandardRuleModel

    def project_all(self) -> Iterator[DocumentProjection]:
        with self.handle.session() as session:
            rows = session.scalars(
                select(self.model).order_by(self.model.rule_id)
            ).all()
        for row in rows:
            provenance = _loads(row.provenance, {})
            source_blocks = list(provenance.get("source_blocks", []) or [])
            authority = (
                AuthorityLevel.L7_RULE_STABLE
                if row.status == "STABLE"
                else AuthorityLevel.L6_RULE_EXPERIMENTAL
            )
            body_parts = [row.description]
            if row.requirement:
                body_parts.append(f"要求: {row.requirement}")
            if row.rationale:
                body_parts.append(f"理由: {row.rationale}")
            if row.risk:
                body_parts.append(f"风险: {row.risk}")
            if row.remediation:
                body_parts.append(f"整改: {row.remediation}")
            english_keywords: list[str] = [row.rule_id, row.level, "rule"]
            if row.domain == "AES-500" or "tool" in row.category:
                english_keywords += ["external tool", "timeout", "tool call"]
            if row.domain == "AES-200" or "agent" in row.category:
                english_keywords += ["agent", "loop", "termination"]
            if row.domain == "AES-600" or "security" in row.category:
                english_keywords += ["security", "authorization", "permission"]
            yield build_projection(
                document_type=DocumentType.STANDARD_RULE,
                entity_id=row.rule_id,
                entity_version=row.current_version,
                title=f"{row.rule_id} {row.title}",
                body="\n".join(body_parts),
            summary=row.requirement or row.description,
                keywords=english_keywords + [row.category, "规则"],
                heading_path=row.domain,
                category=row.category,
                status=row.status,
                authority_level=authority,
                applies_to=row.applies_to,
                source_snapshot="",
                source_blocks=source_blocks,
                evidence_level=row.evidence_level,
                language="",
                citation_text=(row.requirement or row.title)[:300],
                meta={
                    "rule_id": row.rule_id,
                    "rule_level": row.level,
                    "superseded_by": row.superseded_by,
                    "deprecated_in": row.deprecated_in,
                },
            )


class ProfileProjector(EntityProjector):
    """L8: profiles from the S6 registry."""

    document_type = DocumentType.PROFILE

    def __init__(self, handle: StorageHandle) -> None:
        from aes_standards.storage.models import ProfileModel

        self.handle = handle
        self.model = ProfileModel

    def project_all(self) -> Iterator[DocumentProjection]:
        with self.handle.session() as session:
            rows = session.scalars(
                select(self.model).order_by(self.model.profile_id)
            ).all()
        for row in rows:
            rules = _loads(row.rules, [])
            capabilities = _loads(row.required_capabilities, [])
            body_parts = [row.description]
            if rules:
                body_parts.append("规则: " + "；".join(rules))
            if capabilities:
                body_parts.append("能力: " + "；".join(capabilities))
            yield build_projection(
                document_type=DocumentType.PROFILE,
                entity_id=row.profile_id,
                entity_version=row.current_version,
                title=row.title or row.profile_id,
                body="\n".join(body_parts),
                summary=row.description,
                keywords=[row.profile_id, "profile", "画像", "配置模板"],
                heading_path="profiles",
                category="profile",
                status=row.status,
                authority_level=AuthorityLevel.L8_RELEASE,
                source_snapshot="",
                source_blocks=[],
                language="",
                citation_text=(row.description or row.title)[:300],
                meta={"profile_id": row.profile_id, "profiles": [row.profile_id]},
            )


class StandardReleaseProjector(EntityProjector):
    """L8: published standard releases."""

    document_type = DocumentType.STANDARD_RELEASE

    def __init__(self, handle: StorageHandle) -> None:
        from aes_standards.storage.models import StandardReleaseModel

        self.handle = handle
        self.model = StandardReleaseModel

    def project_all(self) -> Iterator[DocumentProjection]:
        with self.handle.session() as session:
            rows = session.scalars(
                select(self.model).order_by(self.model.version)
            ).all()
        for row in rows:
            if row.status != "RELEASED":
                continue
            rule_ids = _loads(row.rule_ids, [])
            profile_ids = _loads(row.profile_ids, [])
            yield build_projection(
                document_type=DocumentType.STANDARD_RELEASE,
                entity_id=f"release:{row.version}",
                entity_version=row.version,
                title=f"AES 标准发布 {row.version}",
                body=f"{row.title}\n{row.description}\n规则: {'，'.join(rule_ids)}\nProfile: {'，'.join(profile_ids)}",
                summary=row.title,
                keywords=["standard release", "标准发布", row.version],
                heading_path="standard-releases",
                category="release",
                status=row.status,
                authority_level=AuthorityLevel.L8_RELEASE,
                source_snapshot="",
                source_blocks=[],
                language="",
                citation_text=f"AES 标准发布 {row.version}: {row.title}",
                meta={"release": row.version, "rule_ids": rule_ids},
            )
