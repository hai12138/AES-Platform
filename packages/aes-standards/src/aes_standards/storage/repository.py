"""Persistence for the S6 standards domain."""

from __future__ import annotations

import json
import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import select, update

from aes_experiments.storage.repository import ExperimentRepository
from aes_knowledge.storage.repository import KnowledgeRepository
from aes_standards.model import (
    CandidateReviewStatus,
    CompilerRun,
    EvidenceAssessment,
    EvidenceLevel,
    ExceptionRecord,
    ExceptionStatus,
    GenerationMethod,
    GovernanceReview,
    MigrationChange,
    MigrationManifest,
    Profile,
    ReleaseStatus,
    RuleCandidate,
    RuleLevel,
    RuleStatus,
    StandardRelease,
    StandardRule,
    StandardSnapshot,
    VerificationSpec,
)
from aes_standards.storage.models import (
    EvidenceAssessmentModel,
    GovernanceDiagnosticModel,
    ProfileModel,
    ProfileVersionModel,
    RuleCandidateModel,
    RuleCandidateSourceModel,
    RuleCandidateVersionModel,
    RuleConflictModel,
    RuleDependencyModel,
    RuleParameterModel,
    RuleReviewModel,
    RuleVerificationSpecModel,
    StandardExceptionModel,
    StandardMigrationModel,
    StandardReleaseModel,
    StandardRuleModel,
    StandardRuleVersionModel,
    StandardSnapshotModel,
    StandardSnapshotRuleModel,
    StandardsCompilerRunModel,
)
from aes_storage.engine import StorageHandle


def _now() -> datetime:
    return datetime.now().astimezone().replace(tzinfo=None)


def _dumps(data: Any) -> str:
    return json.dumps(data, ensure_ascii=False, sort_keys=True, default=str)


def _loads(value: str | None, default: Any) -> Any:
    if not value:
        return default
    try:
        return json.loads(value)
    except json.JSONDecodeError:
        return default


class StandardsRepository:
    def __init__(self, handle: StorageHandle) -> None:
        self.handle = handle
        self.knowledge = KnowledgeRepository(handle)
        self.experiments = ExperimentRepository(handle)

    # ---------------------------------------------------------- candidates
    def create_candidate(self, candidate: RuleCandidate) -> None:
        with self.handle.session() as session:
            existing = session.get(RuleCandidateModel, candidate.candidate_id)
            if existing is None:
                session.add(
                    RuleCandidateModel(
                        id=candidate.candidate_id,
                        version=candidate.version,
                        title=candidate.title,
                        summary=candidate.summary,
                        description=candidate.description,
                        proposed_level=candidate.proposed_level.value,
                        proposed_status=candidate.proposed_status.value,
                        category=candidate.category,
                        domain=candidate.domain,
                        rationale=candidate.rationale,
                        applies_to=candidate.applies_to,
                        requirements=_dumps(candidate.requirements),
                        prohibited_behaviors=_dumps(candidate.prohibited_behaviors),
                        risk_if_violated=candidate.risk_if_violated,
                        remediation=candidate.remediation,
                        verification_spec=_dumps(candidate.verification_spec.to_dict()),
                        source_knowledge=_dumps(candidate.source_knowledge),
                        source_experiments=_dumps(candidate.source_experiments),
                        source_rules=_dumps(candidate.source_rules),
                        evidence_level=candidate.evidence_level.value,
                        evidence_assessment=_dumps(candidate.evidence_assessment.to_dict()),
                        generation_method=candidate.generation_method.value,
                        compiler_id=candidate.compiler_id,
                        compiler_version=candidate.compiler_version,
                        model_provider=candidate.model_provider,
                        model_name=candidate.model_name,
                        prompt_version=candidate.prompt_version,
                        confidence=candidate.confidence,
                        review_status=candidate.review_status.value,
                        review_reason=candidate.review_reason,
                        parameters=_dumps(candidate.parameters),
                        dependencies=_dumps(candidate.dependencies),
                        conflicts=_dumps(candidate.conflicts),
                        content_hash=candidate.content_hash,
                        created_at=candidate.created_at or _now(),
                        updated_at=candidate.updated_at or _now(),
                    )
                )
            else:
                session.execute(
                    update(RuleCandidateModel)
                    .where(RuleCandidateModel.id == candidate.candidate_id)
                    .values(
                        version=candidate.version,
                        title=candidate.title,
                        summary=candidate.summary,
                        description=candidate.description,
                        proposed_level=candidate.proposed_level.value,
                        proposed_status=candidate.proposed_status.value,
                        category=candidate.category,
                        domain=candidate.domain,
                        rationale=candidate.rationale,
                        applies_to=candidate.applies_to,
                        requirements=_dumps(candidate.requirements),
                        prohibited_behaviors=_dumps(candidate.prohibited_behaviors),
                        risk_if_violated=candidate.risk_if_violated,
                        remediation=candidate.remediation,
                        verification_spec=_dumps(candidate.verification_spec.to_dict()),
                        source_knowledge=_dumps(candidate.source_knowledge),
                        source_experiments=_dumps(candidate.source_experiments),
                        source_rules=_dumps(candidate.source_rules),
                        evidence_level=candidate.evidence_level.value,
                        evidence_assessment=_dumps(candidate.evidence_assessment.to_dict()),
                        model_provider=candidate.model_provider,
                        model_name=candidate.model_name,
                        prompt_version=candidate.prompt_version,
                        confidence=candidate.confidence,
                        review_status=candidate.review_status.value,
                        review_reason=candidate.review_reason,
                        parameters=_dumps(candidate.parameters),
                        dependencies=_dumps(candidate.dependencies),
                        conflicts=_dumps(candidate.conflicts),
                        content_hash=candidate.content_hash,
                        updated_at=_now(),
                    )
                )
            version_row = session.scalar(
                select(RuleCandidateVersionModel).where(
                    RuleCandidateVersionModel.candidate_id == candidate.candidate_id,
                    RuleCandidateVersionModel.version == candidate.version,
                )
            )
            if version_row is None:
                session.add(
                    RuleCandidateVersionModel(
                        id=uuid.uuid4().hex,
                        candidate_id=candidate.candidate_id,
                        version=candidate.version,
                        content=_dumps(candidate.to_dict()),
                        content_hash=candidate.content_hash,
                        change_kind="ADDED" if existing is None else "MODIFIED",
                        created_at=_now(),
                    )
                )
            else:
                session.execute(
                    update(RuleCandidateVersionModel)
                    .where(RuleCandidateVersionModel.id == version_row.id)
                    .values(
                        content=_dumps(candidate.to_dict()),
                        content_hash=candidate.content_hash,
                        change_kind="MODIFIED",
                    )
                )

    def get_candidate(self, candidate_id: str) -> RuleCandidate | None:
        with self.handle.session() as session:
            row = session.get(RuleCandidateModel, candidate_id)
            return _candidate_from_model(row) if row else None

    def list_candidates(
        self,
        *,
        status: str | None = None,
        domain: str | None = None,
    ) -> list[RuleCandidate]:
        with self.handle.session() as session:
            query = select(RuleCandidateModel).order_by(RuleCandidateModel.created_at)
            if status:
                query = query.where(RuleCandidateModel.review_status == status)
            if domain:
                query = query.where(RuleCandidateModel.domain == domain)
            rows = session.scalars(query).all()
            return [_candidate_from_model(row) for row in rows]

    def add_candidate_source(
        self, candidate_id: str, source_kind: str, source_id: str, *, role: str = "SUPPORTING"
    ) -> None:
        with self.handle.session() as session:
            existing = session.scalar(
                select(RuleCandidateSourceModel).where(
                    RuleCandidateSourceModel.candidate_id == candidate_id,
                    RuleCandidateSourceModel.source_kind == source_kind,
                    RuleCandidateSourceModel.source_id == source_id,
                )
            )
            if existing is not None:
                return
            session.add(
                RuleCandidateSourceModel(
                    id=uuid.uuid4().hex,
                    candidate_id=candidate_id,
                    source_kind=source_kind,
                    source_id=source_id,
                    role=role,
                    created_at=_now(),
                )
            )

    def candidate_sources(self, candidate_id: str) -> list[dict[str, Any]]:
        with self.handle.session() as session:
            rows = session.scalars(
                select(RuleCandidateSourceModel).where(
                    RuleCandidateSourceModel.candidate_id == candidate_id
                )
            ).all()
            return [
                {
                    "source_kind": row.source_kind,
                    "source_id": row.source_id,
                    "role": row.role,
                }
                for row in rows
            ]

    # --------------------------------------------------------- assessments
    def upsert_assessment(self, assessment: EvidenceAssessment, target_type: str, target_id: str) -> None:
        with self.handle.session() as session:
            existing = session.scalar(
                select(EvidenceAssessmentModel).where(
                    EvidenceAssessmentModel.target_type == target_type,
                    EvidenceAssessmentModel.target_id == target_id,
                )
            )
            if existing is None:
                session.add(
                    EvidenceAssessmentModel(
                        id=uuid.uuid4().hex,
                        target_type=target_type,
                        target_id=target_id,
                        evidence_level=assessment.evidence_level.value,
                        atom_sources=_dumps(assessment.atom_sources),
                        experiment_sources=_dumps(assessment.experiment_sources),
                        project_validation_count=assessment.project_validation_count,
                        detail=_dumps(assessment.detail),
                        review_status=assessment.review_status,
                        calculated_at=assessment.calculated_at or _now(),
                    )
                )
            else:
                session.execute(
                    update(EvidenceAssessmentModel)
                    .where(EvidenceAssessmentModel.id == existing.id)
                    .values(
                        evidence_level=assessment.evidence_level.value,
                        atom_sources=_dumps(assessment.atom_sources),
                        experiment_sources=_dumps(assessment.experiment_sources),
                        project_validation_count=assessment.project_validation_count,
                        detail=_dumps(assessment.detail),
                        review_status=assessment.review_status,
                        calculated_at=assessment.calculated_at or _now(),
                    )
                )

    def get_assessment(self, target_type: str, target_id: str) -> EvidenceAssessment | None:
        with self.handle.session() as session:
            row = session.scalar(
                select(EvidenceAssessmentModel).where(
                    EvidenceAssessmentModel.target_type == target_type,
                    EvidenceAssessmentModel.target_id == target_id,
                )
            )
            if row is None:
                return None
            return EvidenceAssessment(
                evidence_level=EvidenceLevel(row.evidence_level),
                atom_sources=_loads(row.atom_sources, []),
                experiment_sources=_loads(row.experiment_sources, []),
                project_validation_count=row.project_validation_count,
                detail=_loads(row.detail, {}),
                review_status=row.review_status,
                calculated_at=row.calculated_at,
            )

    # -------------------------------------------------------------- rules
    def create_rule(self, rule: StandardRule) -> None:
        with self.handle.session() as session:
            existing = session.scalar(
                select(StandardRuleModel).where(StandardRuleModel.rule_id == rule.rule_id)
            )
            if existing is None:
                session.add(
                    StandardRuleModel(
                        id=rule.rule_id,
                        rule_id=rule.rule_id,
                        current_version=rule.rule_version,
                        title=rule.title,
                        description=rule.description,
                        level=rule.level.value,
                        status=rule.status.value,
                        category=rule.category,
                        domain=rule.domain,
                        scope=rule.scope,
                        applies_to=rule.applies_to,
                        requirement=rule.requirement,
                        rationale=rule.rationale,
                        risk=rule.risk,
                        remediation=rule.remediation,
                        verification=_dumps(rule.verification.to_dict()),
                        evidence_level=rule.evidence_level.value,
                        provenance=_dumps(rule.provenance),
                        parameters=_dumps(rule.parameters),
                        dependencies=_dumps(rule.dependencies),
                        conflicts=_dumps(rule.conflicts),
                        exceptions=_dumps(rule.exceptions),
                        evidence_refs=_dumps(rule.evidence_refs),
                        candidate_refs=_dumps(rule.candidate_refs),
                        supersedes=_dumps(rule.supersedes),
                        superseded_by=rule.superseded_by,
                        introduced_in=rule.introduced_in,
                        deprecated_in=rule.deprecated_in,
                        removed_in=rule.removed_in,
                        maintainer=rule.maintainer,
                        reviewed_at=rule.reviewed_at,
                        content_hash=rule.content_hash,
                        created_at=_now(),
                        updated_at=_now(),
                    )
                )
            else:
                session.execute(
                    update(StandardRuleModel)
                    .where(StandardRuleModel.rule_id == rule.rule_id)
                    .values(
                        current_version=rule.rule_version,
                        title=rule.title,
                        description=rule.description,
                        level=rule.level.value,
                        status=rule.status.value,
                        category=rule.category,
                        domain=rule.domain,
                        scope=rule.scope,
                        applies_to=rule.applies_to,
                        requirement=rule.requirement,
                        rationale=rule.rationale,
                        risk=rule.risk,
                        remediation=rule.remediation,
                        verification=_dumps(rule.verification.to_dict()),
                        evidence_level=rule.evidence_level.value,
                        provenance=_dumps(rule.provenance),
                        parameters=_dumps(rule.parameters),
                        dependencies=_dumps(rule.dependencies),
                        conflicts=_dumps(rule.conflicts),
                        exceptions=_dumps(rule.exceptions),
                        evidence_refs=_dumps(rule.evidence_refs),
                        candidate_refs=_dumps(rule.candidate_refs),
                        supersedes=_dumps(rule.supersedes),
                        superseded_by=rule.superseded_by,
                        introduced_in=rule.introduced_in,
                        deprecated_in=rule.deprecated_in,
                        removed_in=rule.removed_in,
                        maintainer=rule.maintainer,
                        reviewed_at=rule.reviewed_at,
                        content_hash=rule.content_hash,
                        updated_at=_now(),
                    )
                )
            session.add(
                StandardRuleVersionModel(
                    id=uuid.uuid4().hex,
                    rule_id=rule.rule_id,
                    version=rule.rule_version,
                    content=_dumps(rule.to_dict()),
                    content_hash=rule.content_hash,
                    change_kind="ADDED" if existing is None else "MODIFIED",
                    published=existing is not None,
                    created_at=_now(),
                )
            )

    def get_rule(self, rule_id: str) -> StandardRule | None:
        with self.handle.session() as session:
            row = session.scalar(
                select(StandardRuleModel).where(StandardRuleModel.rule_id == rule_id)
            )
            return _rule_from_model(row) if row else None

    def get_rule_version(self, rule_id: str, version: str) -> StandardRule | None:
        with self.handle.session() as session:
            row = session.scalar(
                select(StandardRuleVersionModel).where(
                    StandardRuleVersionModel.rule_id == rule_id,
                    StandardRuleVersionModel.version == version,
                )
            )
            if row is None:
                return None
            return StandardRule.from_dict(_loads(row.content, {}))

    def list_rules(
        self,
        *,
        status: str | None = None,
        domain: str | None = None,
        level: str | None = None,
    ) -> list[StandardRule]:
        with self.handle.session() as session:
            query = select(StandardRuleModel).order_by(StandardRuleModel.rule_id)
            if status:
                query = query.where(StandardRuleModel.status == status)
            if domain:
                query = query.where(StandardRuleModel.domain == domain)
            if level:
                query = query.where(StandardRuleModel.level == level)
            rows = session.scalars(query).all()
            return [_rule_from_model(row) for row in rows]

    def next_rule_seq(self, domain: str) -> int:
        with self.handle.session() as session:
            rows = session.scalars(
                select(StandardRuleModel.rule_id).where(
                    StandardRuleModel.domain == domain
                )
            ).all()
        max_seq = 0
        for rule_id in rows:
            try:
                max_seq = max(max_seq, int(rule_id.rsplit("-", 1)[-1]))
            except (ValueError, IndexError):
                continue
        return max_seq + 1

    def add_verification_spec(self, rule_id: str, version: str, spec: dict[str, Any]) -> None:
        with self.handle.session() as session:
            session.add(
                RuleVerificationSpecModel(
                    id=uuid.uuid4().hex,
                    rule_id=rule_id,
                    version=version,
                    verification_type=str(spec.get("verification_type", "MANUAL")),
                    spec=_dumps(spec),
                    created_at=_now(),
                )
            )

    def add_rule_parameter(self, rule_id: str, version: str, parameter: dict[str, Any]) -> None:
        with self.handle.session() as session:
            session.add(
                RuleParameterModel(
                    id=uuid.uuid4().hex,
                    rule_id=rule_id,
                    version=version,
                    name=str(parameter.get("name", "")),
                    param_type=str(parameter.get("type", "integer")),
                    default=_dumps(parameter.get("default")),
                    minimum=parameter.get("minimum"),
                    maximum=parameter.get("maximum"),
                    unit=parameter.get("unit"),
                    source=str(parameter.get("source", "rule")),
                    description=str(parameter.get("description", "")),
                )
            )

    def add_rule_dependency(
        self, rule_id: str, depends_on: str, relation: str
    ) -> None:
        with self.handle.session() as session:
            session.add(
                RuleDependencyModel(
                    id=uuid.uuid4().hex,
                    rule_id=rule_id,
                    depends_on=depends_on,
                    relation=relation,
                    created_at=_now(),
                )
            )

    def list_rule_dependencies(self, rule_id: str) -> list[dict[str, Any]]:
        with self.handle.session() as session:
            rows = session.scalars(
                select(RuleDependencyModel).where(RuleDependencyModel.rule_id == rule_id)
            ).all()
            return [
                {"depends_on": row.depends_on, "relation": row.relation} for row in rows
            ]

    def add_rule_conflict(
        self,
        rule_id: str,
        conflicts_with: str,
        conflict_type: str,
        *,
        description: str = "",
        resolution_status: str = "OPEN",
    ) -> None:
        with self.handle.session() as session:
            session.add(
                RuleConflictModel(
                    id=uuid.uuid4().hex,
                    rule_id=rule_id,
                    conflicts_with=conflicts_with,
                    conflict_type=conflict_type,
                    description=description,
                    resolution_status=resolution_status,
                    resolution_note="",
                    created_at=_now(),
                )
            )

    def list_rule_conflicts(self, rule_id: str | None = None) -> list[dict[str, Any]]:
        with self.handle.session() as session:
            query = select(RuleConflictModel).order_by(RuleConflictModel.created_at)
            if rule_id:
                query = query.where(RuleConflictModel.rule_id == rule_id)
            rows = session.scalars(query).all()
            return [
                {
                    "rule_id": row.rule_id,
                    "conflicts_with": row.conflicts_with,
                    "conflict_type": row.conflict_type,
                    "description": row.description,
                    "resolution_status": row.resolution_status,
                    "resolution_note": row.resolution_note,
                }
                for row in rows
            ]

    def resolve_conflict(
        self, rule_id: str, conflicts_with: str, conflict_type: str, note: str
    ) -> None:
        with self.handle.session() as session:
            session.execute(
                update(RuleConflictModel)
                .where(
                    RuleConflictModel.rule_id == rule_id,
                    RuleConflictModel.conflicts_with == conflicts_with,
                    RuleConflictModel.conflict_type == conflict_type,
                )
                .values(resolution_status="RESOLVED", resolution_note=note)
            )

    # -------------------------------------------------------------- reviews
    def record_review(self, review: GovernanceReview) -> None:
        with self.handle.session() as session:
            session.add(
                RuleReviewModel(
                    id=review.review_id,
                    target_type=review.target_type,
                    target_id=review.target_id,
                    decision=review.decision,
                    reviewer_id=review.reviewer_id,
                    reviewer_type="HUMAN",
                    reason=review.reason,
                    evidence_level_before=review.evidence_level_before,
                    evidence_level_after=review.evidence_level_after,
                    created_at=review.created_at or _now(),
                )
            )

    def reviews_for_target(self, target_type: str, target_id: str) -> list[dict[str, Any]]:
        with self.handle.session() as session:
            rows = session.scalars(
                select(RuleReviewModel)
                .where(
                    RuleReviewModel.target_type == target_type,
                    RuleReviewModel.target_id == target_id,
                )
                .order_by(RuleReviewModel.created_at)
            ).all()
            return [
                {
                    "id": row.id,
                    "decision": row.decision,
                    "reviewer_id": row.reviewer_id,
                    "reviewer_type": row.reviewer_type,
                    "reason": row.reason,
                    "evidence_level_before": row.evidence_level_before,
                    "evidence_level_after": row.evidence_level_after,
                    "created_at": row.created_at,
                }
                for row in rows
            ]

    # ------------------------------------------------------------- profiles
    def create_profile(self, profile: Profile) -> None:
        with self.handle.session() as session:
            existing = session.get(ProfileModel, profile.profile_id)
            if existing is None:
                session.add(
                    ProfileModel(
                        id=profile.profile_id,
                        profile_id=profile.profile_id,
                        current_version=profile.version,
                        name=profile.name,
                        title=profile.title,
                        description=profile.description,
                        status=profile.status.value,
                        base_profiles=_dumps(profile.base_profiles),
                        enabled_rule_scopes=_dumps(profile.enabled_rule_scopes),
                        rules=_dumps(profile.rules),
                        excludes=_dumps(profile.excludes),
                        rule_parameters=_dumps(profile.rule_parameters),
                        protected_rule_scope=_dumps(profile.protected_rule_scope),
                        required_capabilities=_dumps(profile.required_capabilities),
                        recommended_skills=_dumps(profile.recommended_skills),
                        required_evaluations=_dumps(profile.required_evaluations),
                        conflict_resolutions=_dumps(profile.conflict_resolutions),
                        templates=_dumps(profile.templates),
                        content_hash=profile.content_hash,
                        introduced_in=profile.introduced_in,
                        created_at=_now(),
                        updated_at=_now(),
                    )
                )
            else:
                session.execute(
                    update(ProfileModel)
                    .where(ProfileModel.id == profile.profile_id)
                    .values(
                        current_version=profile.version,
                        name=profile.name,
                        title=profile.title,
                        description=profile.description,
                        status=profile.status.value,
                        base_profiles=_dumps(profile.base_profiles),
                        enabled_rule_scopes=_dumps(profile.enabled_rule_scopes),
                        rules=_dumps(profile.rules),
                        excludes=_dumps(profile.excludes),
                        rule_parameters=_dumps(profile.rule_parameters),
                        protected_rule_scope=_dumps(profile.protected_rule_scope),
                        required_capabilities=_dumps(profile.required_capabilities),
                        recommended_skills=_dumps(profile.recommended_skills),
                        required_evaluations=_dumps(profile.required_evaluations),
                        conflict_resolutions=_dumps(profile.conflict_resolutions),
                        templates=_dumps(profile.templates),
                        content_hash=profile.content_hash,
                        introduced_in=profile.introduced_in,
                        updated_at=_now(),
                    )
                )
            version_row = session.scalar(
                select(ProfileVersionModel).where(
                    ProfileVersionModel.profile_id == profile.profile_id,
                    ProfileVersionModel.version == profile.version,
                )
            )
            if version_row is None:
                session.add(
                    ProfileVersionModel(
                        id=uuid.uuid4().hex,
                        profile_id=profile.profile_id,
                        version=profile.version,
                        content=_dumps(profile.to_dict()),
                        content_hash=profile.content_hash,
                        published=existing is not None,
                        created_at=_now(),
                    )
                )
            else:
                session.execute(
                    update(ProfileVersionModel)
                    .where(ProfileVersionModel.id == version_row.id)
                    .values(
                        content=_dumps(profile.to_dict()),
                        content_hash=profile.content_hash,
                        published=True,
                    )
                )

    def get_profile(self, profile_id: str) -> Profile | None:
        with self.handle.session() as session:
            row = session.get(ProfileModel, profile_id)
            return _profile_from_model(row) if row else None

    def get_profile_version(self, profile_id: str, version: str) -> Profile | None:
        with self.handle.session() as session:
            row = session.scalar(
                select(ProfileVersionModel).where(
                    ProfileVersionModel.profile_id == profile_id,
                    ProfileVersionModel.version == version,
                )
            )
            if row is None:
                return None
            return Profile.from_dict(_loads(row.content, {}))

    def list_profiles(self) -> list[Profile]:
        with self.handle.session() as session:
            rows = session.scalars(
                select(ProfileModel).order_by(ProfileModel.profile_id)
            ).all()
            return [_profile_from_model(row) for row in rows]

    def add_profile_rule(self, profile_id: str, version: str, rule_id: str, source: str) -> None:
        from aes_standards.storage.models import ProfileRuleModel

        with self.handle.session() as session:
            session.add(
                ProfileRuleModel(
                    id=uuid.uuid4().hex,
                    profile_id=profile_id,
                    version=version,
                    rule_id=rule_id,
                    source=source,
                )
            )

    def add_profile_parameter(
        self, profile_id: str, version: str, rule_id: str, name: str, value: Any
    ) -> None:
        from aes_standards.storage.models import ProfileParameterModel

        with self.handle.session() as session:
            session.add(
                ProfileParameterModel(
                    id=uuid.uuid4().hex,
                    profile_id=profile_id,
                    version=version,
                    rule_id=rule_id,
                    name=name,
                    value=_dumps(value),
                )
            )

    # -------------------------------------------------------------- releases
    def create_release(self, release: StandardRelease) -> None:
        with self.handle.session() as session:
            session.add(
                StandardReleaseModel(
                    id=release.release_id,
                    release_id=release.release_id,
                    version=release.version,
                    title=release.title,
                    description=release.description,
                    status=release.status.value,
                    rule_ids=_dumps(release.rule_ids),
                    profile_ids=_dumps(release.profile_ids),
                    snapshot_id=release.snapshot_id,
                    content_hash=release.content_hash,
                    created_at=release.created_at or _now(),
                )
            )

    def get_release(self, version: str) -> StandardRelease | None:
        with self.handle.session() as session:
            row = session.scalar(
                select(StandardReleaseModel).where(
                    StandardReleaseModel.version == version
                )
            )
            if row is None:
                return None
            return StandardRelease(
                release_id=row.release_id,
                version=row.version,
                title=row.title,
                description=row.description,
                status=ReleaseStatus(row.status),
                rule_ids=_loads(row.rule_ids, []),
                profile_ids=_loads(row.profile_ids, []),
                snapshot_id=row.snapshot_id or "",
                content_hash=row.content_hash,
                created_at=row.created_at,
            )

    def list_releases(self) -> list[StandardRelease]:
        with self.handle.session() as session:
            rows = session.scalars(
                select(StandardReleaseModel).order_by(StandardReleaseModel.version)
            ).all()
            return [
                StandardRelease(
                    release_id=row.release_id,
                    version=row.version,
                    title=row.title,
                    description=row.description,
                    status=ReleaseStatus(row.status),
                    rule_ids=_loads(row.rule_ids, []),
                    profile_ids=_loads(row.profile_ids, []),
                    snapshot_id=row.snapshot_id or "",
                    content_hash=row.content_hash,
                    created_at=row.created_at,
                )
                for row in rows
            ]

    def create_snapshot(self, snapshot: StandardSnapshot) -> None:
        with self.handle.session() as session:
            session.add(
                StandardSnapshotModel(
                    id=snapshot.snapshot_id,
                    snapshot_id=snapshot.snapshot_id,
                    release_version=snapshot.release_version,
                    rules=_dumps(snapshot.rules),
                    profiles=_dumps(snapshot.profiles),
                    content_hash=snapshot.content_hash,
                    created_at=snapshot.created_at or _now(),
                )
            )
            for rule in snapshot.rules:
                session.add(
                    StandardSnapshotRuleModel(
                        id=uuid.uuid4().hex,
                        snapshot_id=snapshot.snapshot_id,
                        rule_id=str(rule.get("rule_id", "")),
                        rule_version=str(rule.get("rule_version", "")),
                    )
                )

    def get_snapshot(self, snapshot_id: str) -> StandardSnapshot | None:
        with self.handle.session() as session:
            row = session.get(StandardSnapshotModel, snapshot_id)
            if row is None:
                return None
            return StandardSnapshot(
                snapshot_id=row.snapshot_id,
                release_version=row.release_version,
                rules=_loads(row.rules, []),
                profiles=_loads(row.profiles, []),
                content_hash=row.content_hash,
                created_at=row.created_at,
            )

    # ------------------------------------------------------------ exceptions
    def create_exception(self, record: ExceptionRecord) -> None:
        with self.handle.session() as session:
            session.add(
                StandardExceptionModel(
                    id=record.exception_id,
                    exception_id=record.exception_id,
                    rule_id=record.rule_id,
                    rule_version=record.rule_version,
                    scope=record.scope,
                    project_id=record.project_id,
                    profile_id=record.profile_id,
                    reason=record.reason,
                    evidence=record.evidence,
                    risk_acceptance=record.risk_acceptance,
                    approved_by=record.approved_by,
                    compensating_controls=_dumps(record.compensating_controls),
                    status=record.status.value,
                    created_at=record.created_at,
                    expires_at=record.expires_at,
                    review_at=record.review_at,
                )
            )

    def get_exception(self, exception_id: str) -> ExceptionRecord | None:
        with self.handle.session() as session:
            row = session.get(StandardExceptionModel, exception_id)
            return _exception_from_model(row) if row else None

    def list_exceptions(self, rule_id: str | None = None) -> list[ExceptionRecord]:
        with self.handle.session() as session:
            query = select(StandardExceptionModel).order_by(
                StandardExceptionModel.created_at
            )
            if rule_id:
                query = query.where(StandardExceptionModel.rule_id == rule_id)
            rows = session.scalars(query).all()
            return [_exception_from_model(row) for row in rows]

    def update_exception_status(
        self, exception_id: str, status: ExceptionStatus
    ) -> None:
        with self.handle.session() as session:
            session.execute(
                update(StandardExceptionModel)
                .where(StandardExceptionModel.id == exception_id)
                .values(status=status.value)
            )

    def update_exception(
        self, exception_id: str, *, status: ExceptionStatus, approved_by: str
    ) -> None:
        with self.handle.session() as session:
            session.execute(
                update(StandardExceptionModel)
                .where(StandardExceptionModel.id == exception_id)
                .values(status=status.value, approved_by=approved_by)
            )

    # ------------------------------------------------------------- migrations
    def create_migration(self, manifest: MigrationManifest) -> None:
        with self.handle.session() as session:
            session.add(
                StandardMigrationModel(
                    id=manifest.migration_id,
                    migration_id=manifest.migration_id,
                    from_standard=manifest.from_standard,
                    to_standard=manifest.to_standard,
                    manifest=_dumps(manifest.to_dict()),
                    created_at=_now(),
                )
            )

    def get_migration(self, migration_id: str) -> MigrationManifest | None:
        with self.handle.session() as session:
            row = session.get(StandardMigrationModel, migration_id)
            if row is None:
                return None
            data = _loads(row.manifest, {})
            return MigrationManifest(
                migration_id=data.get("migration_id", row.migration_id),
                from_standard=data.get("from_standard", row.from_standard),
                to_standard=data.get("to_standard", row.to_standard),
                rule_changes=[
                    MigrationChange(
                        rule_id=change["rule_id"],
                        change_kind=change["change_kind"],
                        from_version=change.get("from_version"),
                        to_version=change.get("to_version"),
                        note=change.get("note", ""),
                    )
                    for change in data.get("rule_changes", [])
                ],
                profile_changes=[],
                parameter_changes=data.get("parameter_changes", []),
                deprecated_rules=data.get("deprecated_rules", []),
                replacement_rules=data.get("replacement_rules", []),
                breaking_changes=data.get("breaking_changes", []),
                project_actions=data.get("project_actions", []),
                validator_requirements=data.get("validator_requirements", []),
                rollback=data.get("rollback", ""),
            )

    # ---------------------------------------------------------- diagnostics
    def add_diagnostic(
        self,
        *,
        level: str,
        code: str,
        message: str,
        target_type: str | None = None,
        target_id: str | None = None,
        meta: dict[str, Any] | None = None,
    ) -> None:
        with self.handle.session() as session:
            session.add(
                GovernanceDiagnosticModel(
                    id=uuid.uuid4().hex,
                    level=level,
                    code=code,
                    message=message,
                    target_type=target_type,
                    target_id=target_id,
                    meta=_dumps(meta or {}),
                    created_at=_now(),
                )
            )

    def diagnostics(self) -> list[dict[str, Any]]:
        with self.handle.session() as session:
            rows = session.scalars(
                select(GovernanceDiagnosticModel).order_by(
                    GovernanceDiagnosticModel.created_at
                )
            ).all()
            return [
                {
                    "id": row.id,
                    "level": row.level,
                    "code": row.code,
                    "message": row.message,
                    "target_type": row.target_type,
                    "target_id": row.target_id,
                    "meta": _loads(row.meta, {}),
                }
                for row in rows
            ]

    # ---------------------------------------------------------- compiler runs
    def create_compiler_run(self, run: CompilerRun) -> None:
        with self.handle.session() as session:
            session.add(
                StandardsCompilerRunModel(
                    id=run.run_id,
                    compiler_version=run.compiler_version,
                    prompt_version=run.prompt_version,
                    status=run.status,
                    input_hash=run.input_hash,
                    output_hash=run.output_hash,
                    counts=_dumps(run.counts),
                    diagnostics=_dumps(run.diagnostics),
                    incremental=run.incremental,
                    based_on_run_id=run.based_on_run_id,
                    started_at=run.started_at,
                    completed_at=run.completed_at,
                )
            )

    def update_compiler_run(
        self,
        run_id: str,
        *,
        status: str,
        completed_at: datetime,
        output_hash: str | None,
        counts: dict[str, int],
        diagnostics: list[dict[str, Any]],
    ) -> None:
        with self.handle.session() as session:
            session.execute(
                update(StandardsCompilerRunModel)
                .where(StandardsCompilerRunModel.id == run_id)
                .values(
                    status=status,
                    completed_at=completed_at,
                    output_hash=output_hash,
                    counts=_dumps(counts),
                    diagnostics=_dumps(diagnostics),
                )
            )

    def get_compiler_run_by_input(self, input_hash: str) -> CompilerRun | None:
        with self.handle.session() as session:
            row = session.scalar(
                select(StandardsCompilerRunModel).where(
                    StandardsCompilerRunModel.input_hash == input_hash
                )
            )
            return _run_from_model(row) if row else None

    def list_compiler_runs(self) -> list[CompilerRun]:
        with self.handle.session() as session:
            rows = session.scalars(
                select(StandardsCompilerRunModel).order_by(
                    StandardsCompilerRunModel.started_at.desc()
                )
            ).all()
            return [_run_from_model(row) for row in rows]


def _candidate_from_model(row: RuleCandidateModel) -> RuleCandidate:
    return RuleCandidate(
        candidate_id=row.id,
        version=row.version,
        title=row.title,
        summary=row.summary,
        description=row.description,
        proposed_level=RuleLevel(row.proposed_level),
        proposed_status=RuleStatus(row.proposed_status),
        category=row.category,
        domain=row.domain,
        rationale=row.rationale,
        applies_to=row.applies_to,
        requirements=_loads(row.requirements, []),
        prohibited_behaviors=_loads(row.prohibited_behaviors, []),
        risk_if_violated=row.risk_if_violated,
        remediation=row.remediation,
        verification_spec=VerificationSpec.from_dict(_loads(row.verification_spec, {})),
        source_knowledge=_loads(row.source_knowledge, []),
        source_experiments=_loads(row.source_experiments, []),
        source_rules=_loads(row.source_rules, []),
        evidence_level=EvidenceLevel(row.evidence_level),
        evidence_assessment=EvidenceAssessment(
            evidence_level=EvidenceLevel(row.evidence_level),
            detail=_loads(row.evidence_assessment, {}),
        ),
        generation_method=GenerationMethod(row.generation_method),
        compiler_id=row.compiler_id,
        compiler_version=row.compiler_version,
        model_provider=row.model_provider,
        model_name=row.model_name,
        prompt_version=row.prompt_version,
        confidence=row.confidence,
        review_status=CandidateReviewStatus(row.review_status),
        review_reason=row.review_reason,
        parameters=_loads(row.parameters, {}),
        dependencies=_loads(row.dependencies, []),
        conflicts=_loads(row.conflicts, []),
        content_hash=row.content_hash,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


def _rule_from_model(row: StandardRuleModel) -> StandardRule:
    return StandardRule(
        rule_id=row.rule_id,
        rule_version=row.current_version,
        title=row.title,
        description=row.description,
        level=RuleLevel(row.level),
        status=RuleStatus(row.status),
        category=row.category,
        domain=row.domain,
        scope=row.scope,
        applies_to=row.applies_to,
        requirement=row.requirement,
        rationale=row.rationale,
        risk=row.risk,
        remediation=row.remediation,
        verification=VerificationSpec.from_dict(_loads(row.verification, {})),
        evidence_level=EvidenceLevel(row.evidence_level),
        provenance=_loads(row.provenance, {}),
        parameters=_loads(row.parameters, {}),
        dependencies=_loads(row.dependencies, []),
        conflicts=_loads(row.conflicts, []),
        exceptions=_loads(row.exceptions, []),
        evidence_refs=_loads(row.evidence_refs, []),
        candidate_refs=_loads(row.candidate_refs, []),
        supersedes=_loads(row.supersedes, []),
        superseded_by=row.superseded_by,
        introduced_in=row.introduced_in,
        deprecated_in=row.deprecated_in,
        removed_in=row.removed_in,
        maintainer=row.maintainer,
        reviewed_at=row.reviewed_at,
        content_hash=row.content_hash,
    )


def _profile_from_model(row: ProfileModel) -> Profile:
    return Profile(
        profile_id=row.profile_id,
        version=row.current_version,
        name=row.name,
        title=row.title,
        description=row.description,
        status=RuleStatus(row.status),
        base_profiles=_loads(row.base_profiles, []),
        enabled_rule_scopes=_loads(row.enabled_rule_scopes, []),
        rules=_loads(row.rules, []),
        excludes=_loads(row.excludes, []),
        rule_parameters=_loads(row.rule_parameters, {}),
        protected_rule_scope=_loads(row.protected_rule_scope, []),
        required_capabilities=_loads(row.required_capabilities, []),
        recommended_skills=_loads(row.recommended_skills, []),
        required_evaluations=_loads(row.required_evaluations, []),
        conflict_resolutions=_loads(row.conflict_resolutions, []),
        templates=_loads(row.templates, []),
        content_hash=row.content_hash,
        introduced_in=row.introduced_in,
    )


def _exception_from_model(row: StandardExceptionModel) -> ExceptionRecord:
    return ExceptionRecord(
        exception_id=row.exception_id,
        rule_id=row.rule_id,
        rule_version=row.rule_version,
        scope=row.scope,
        project_id=row.project_id,
        profile_id=row.profile_id,
        reason=row.reason,
        evidence=row.evidence,
        risk_acceptance=row.risk_acceptance,
        approved_by=row.approved_by,
        compensating_controls=_loads(row.compensating_controls, []),
        status=ExceptionStatus(row.status),
        created_at=row.created_at,
        expires_at=row.expires_at,
        review_at=row.review_at,
    )


def _run_from_model(row: StandardsCompilerRunModel) -> CompilerRun | None:
    if row is None:
        return None
    return CompilerRun(
        run_id=row.id,
        compiler_version=row.compiler_version,
        prompt_version=row.prompt_version,
        status=row.status,
        input_hash=row.input_hash,
        output_hash=row.output_hash,
        counts=_loads(row.counts, {}),
        diagnostics=_loads(row.diagnostics, []),
        incremental=row.incremental,
        based_on_run_id=row.based_on_run_id,
        started_at=row.started_at,
        completed_at=row.completed_at,
    )
