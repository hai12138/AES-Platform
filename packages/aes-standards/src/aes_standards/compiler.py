"""Standards Compiler: accepted knowledge + reviewed results -> Rule Candidates."""

from __future__ import annotations

import hashlib
import re
import uuid
from dataclasses import replace
from datetime import datetime
from typing import Any, Protocol

from aes_standards.domains import infer_domain
from aes_standards.evidence_level import EvidenceLevelCalculator
from aes_standards.evidence import StandardsEvidence
from aes_standards.model import (
    CandidateReviewStatus,
    CompilerRun,
    EvidenceLevel,
    GenerationMethod,
    RuleCandidate,
    RuleLevel,
    RuleStatus,
)
from aes_standards.storage.repository import StandardsRepository
from aes_standards.verification import default_verification_spec
from aes_standards.version import COMPILER_VERSION, PROMPT_VERSION

SLUG_RE = re.compile(r"[^a-z0-9]+")


def _sha256(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _normalize_title(title: str) -> str:
    return SLUG_RE.sub("-", title.lower()).strip("-")[:64]


def candidate_id_for(dedup_key: str) -> str:
    """Stable CAND-<digits> id derived from a dedup key (frozen pattern)."""
    digest = _sha256(dedup_key)
    number = int(digest[:14], 16) % (10**12)
    return f"CAND-{number:012d}"


def proposed_level_for(evidence: EvidenceLevel) -> RuleLevel:
    if evidence is EvidenceLevel.E4:
        return RuleLevel.MUST
    if evidence in (EvidenceLevel.E1, EvidenceLevel.E2, EvidenceLevel.E3):
        return RuleLevel.SHOULD
    return RuleLevel.MAY


def proposed_status_for(evidence: EvidenceLevel) -> RuleStatus:
    if evidence is EvidenceLevel.E2:
        return RuleStatus.EXPERIMENTAL
    if evidence in (EvidenceLevel.E3, EvidenceLevel.E4):
        return RuleStatus.STABLE
    if evidence is EvidenceLevel.E1:
        return RuleStatus.PROPOSED
    return RuleStatus.DRAFT


class CandidateModelProvider(Protocol):
    """Optional model-assisted candidate generation (never sets level/status)."""

    name: str

    def generate_candidates(
        self, atom: dict[str, Any], *, context: dict[str, Any]
    ) -> list[dict[str, Any]]: ...


class StandardsCompiler:
    def __init__(
        self,
        repository: StandardsRepository,
        *,
        evidence: StandardsEvidence | None = None,
        model_provider: CandidateModelProvider | None = None,
    ) -> None:
        self.repository = repository
        self.evidence = evidence
        self.model_provider = model_provider
        self.calculator = EvidenceLevelCalculator()

    def compile(
        self,
        *,
        source_scope: str = "all",
        incremental: bool = True,
        full_rebuild: bool = False,
    ) -> dict[str, Any]:
        atoms = self._accepted_atoms()
        results = self._reviewed_results()
        input_hash = _sha256(
            f"{COMPILER_VERSION}|{PROMPT_VERSION}|{source_scope}|"
            f"{_sha256(_canonical(atoms))}|{_sha256(_canonical(results))}"
        )
        existing_run = self.repository.get_compiler_run_by_input(input_hash)
        if incremental and not full_rebuild and existing_run is not None:
            if existing_run.status in ("COMPLETED", "PARTIAL"):
                return self._result_from_run(existing_run)
        run_id = uuid.uuid4().hex
        started = datetime.now().astimezone().replace(tzinfo=None)
        run = CompilerRun(
            run_id=run_id,
            compiler_version=COMPILER_VERSION,
            prompt_version=PROMPT_VERSION,
            status="RUNNING",
            input_hash=input_hash,
            output_hash=None,
            counts={},
            diagnostics=[],
            incremental=incremental and not full_rebuild,
            based_on_run_id=existing_run.run_id if existing_run else None,
            started_at=started,
            completed_at=None,
        )
        self.repository.create_compiler_run(run)

        created = 0
        updated = 0
        reused = 0
        diagnostics: list[dict[str, Any]] = []
        output_items: list[str] = []
        for atom in atoms:
            candidate = self._candidate_for_atom(atom, results)
            if candidate is None:
                continue
            existing = self.repository.get_candidate(candidate.candidate_id)
            if existing is None:
                self.repository.create_candidate(candidate)
                created += 1
                output_items.append(candidate.candidate_id)
            elif existing.content_hash == candidate.content_hash:
                reused += 1
                output_items.append(candidate.candidate_id)
            else:
                # Never silently overwrite governance decisions.
                if existing.review_status is CandidateReviewStatus.REJECTED:
                    diagnostics.append(
                        {
                            "level": "WARNING",
                            "code": "rejected-candidate-unchanged",
                            "message": (
                                f"candidate {candidate.candidate_id} is REJECTED; "
                                "new evidence requires a new review"
                            ),
                        }
                    )
                    continue
                if existing.review_status is CandidateReviewStatus.ACCEPTED:
                    candidate = replace(
                        candidate,
                        version=existing.version + 1,
                        review_status=CandidateReviewStatus.REVIEW_REQUIRED,
                        review_reason="source evidence changed",
                    )
                self.repository.create_candidate(candidate)
                updated += 1
                output_items.append(candidate.candidate_id)
            self.repository.upsert_assessment(
                candidate.evidence_assessment, "RULE_CANDIDATE", candidate.candidate_id
            )
            for atom_id in candidate.source_knowledge:
                self.repository.add_candidate_source(
                    candidate.candidate_id, "KNOWLEDGE_ATOM", atom_id
                )
            for result_id in candidate.source_experiments:
                self.repository.add_candidate_source(
                    candidate.candidate_id, "EXPERIMENT_RESULT", result_id
                )
            if self.evidence is not None:
                self.evidence.register_candidate(
                    candidate=candidate,
                    atom_ids=candidate.source_knowledge,
                    experiment_ids=candidate.source_experiments,
                )

        counts = {
            "created": created,
            "updated": updated,
            "reused": reused,
            "candidates": len(output_items),
        }
        output_hash = _sha256(_canonical(output_items))
        completed = datetime.now().astimezone().replace(tzinfo=None)
        self.repository.update_compiler_run(
            run_id,
            status="COMPLETED",
            completed_at=completed,
            output_hash=output_hash,
            counts=counts,
            diagnostics=diagnostics,
        )
        return {
            "run_id": run_id,
            "status": "COMPLETED",
            "counts": counts,
            "diagnostics": diagnostics,
            "output_hash": output_hash,
            "input_hash": input_hash,
        }

    def _accepted_atoms(self) -> list[dict[str, Any]]:
        atoms = self.repository.knowledge.list_atoms(status="ACCEPTED")
        result: list[dict[str, Any]] = []
        for atom in atoms:
            sources = self.repository.knowledge.atom_sources(atom.knowledge_id)
            result.append(
                {
                    "knowledge_id": atom.knowledge_id,
                    "atom_type": atom.atom_type.value,
                    "title": atom.title,
                    "statement": atom.statement,
                    "generation_method": atom.generation_method.value,
                    "confidence": atom.confidence,
                    "source_count": len(sources),
                }
            )
        return result

    def _reviewed_results(self) -> list[dict[str, Any]]:
        experiments = self.repository.experiments.list_experiments()
        result: list[dict[str, Any]] = []
        for experiment in experiments:
            for record in self.repository.experiments.list_results(experiment.experiment_id):
                result.append(
                    {
                        "result_id": record.result_id,
                        "experiment_id": record.experiment_id,
                        "run_id": record.run_id,
                        "status": record.status.value,
                        "gate_results": [
                            {
                                "gate_id": gate.gate_id,
                                "passed": gate.passed,
                                "blocking": gate.blocking,
                            }
                            for gate in record.gate_results
                        ],
                        "artifacts": [a.artifact_id for a in record.artifacts],
                    }
                )
        return result

    def _candidate_for_atom(
        self, atom: dict[str, Any], results: list[dict[str, Any]]
    ) -> RuleCandidate | None:
        title = atom.get("title") or ""
        text = f"{title} {atom.get('statement') or ''}"
        if not text.strip():
            return None
        domain = infer_domain(text, atom.get("atom_type"))
        dedup_key = f"{domain}|{_normalize_title(title)}"
        assessment = self.calculator.assess(
            atoms=[atom],
            experiments=results,
        )
        evidence = assessment.evidence_level
        if not atom.get("source_count"):
            assessment = replace(
                assessment,
                evidence_level=EvidenceLevel.E0,
                review_status="REVIEW_REQUIRED",
            )
            evidence = EvidenceLevel.E0
        verification_spec = default_verification_spec(atom.get("atom_type") or "")
        model_fields: dict[str, Any] = {}
        if self.model_provider is not None:
            model_fields = self._model_candidate(atom)
        now = datetime.now().astimezone().replace(tzinfo=None)
        candidate = RuleCandidate(
            candidate_id=candidate_id_for(dedup_key),
            version=1,
            title=title,
            summary=str(model_fields.get("summary") or ""),
            description=str(model_fields.get("description") or ""),
            proposed_level=proposed_level_for(evidence),
            proposed_status=proposed_status_for(evidence),
            category=atom.get("atom_type") or "",
            domain=domain,
            rationale=str(atom.get("statement") or ""),
            applies_to=str(model_fields.get("applies_to") or ""),
            requirements=[str(model_fields.get("requirement") or text)],
            prohibited_behaviors=[
                str(item) for item in (model_fields.get("prohibited_behaviors") or [])
            ],
            risk_if_violated=str(model_fields.get("risk_if_violated") or ""),
            remediation=str(model_fields.get("remediation") or ""),
            verification_spec=verification_spec,
            source_knowledge=[atom["knowledge_id"]],
            source_experiments=[r["result_id"] for r in results if r["status"] in ("PASSED", "PARTIAL")],
            source_rules=[],
            evidence_level=evidence,
            evidence_assessment=assessment,
            generation_method=(
                GenerationMethod.MODEL_ASSISTED
                if self.model_provider is not None
                else GenerationMethod.DETERMINISTIC
            ),
            compiler_id="standards-compiler",
            compiler_version=COMPILER_VERSION,
            model_provider=self.model_provider.name if self.model_provider else None,
            model_name=str(model_fields.get("model_name") or ""),
            prompt_version=PROMPT_VERSION,
            confidence=float(model_fields.get("confidence") or 0.0),
            review_status=(
                CandidateReviewStatus.REVIEW_REQUIRED
                if not atom.get("source_count") or self.model_provider is not None
                else CandidateReviewStatus.GENERATED
            ),
            parameters=dict(model_fields.get("parameters") or {}),
            created_at=now,
            updated_at=now,
        )
        content_hash = candidate.hash_payload()
        return replace(candidate, content_hash=content_hash)

    def _model_candidate(self, atom: dict[str, Any]) -> dict[str, Any]:
        assert self.model_provider is not None
        try:
            outputs = self.model_provider.generate_candidates(
                atom, context={"atom_type": atom.get("atom_type")}
            )
        except Exception:  # noqa: BLE001 - provider failure degrades to deterministic
            return {}
        if not outputs:
            return {}
        output = outputs[0]
        allowed = {
            "summary", "description", "applies_to", "requirement",
            "prohibited_behaviors", "risk_if_violated", "remediation",
            "parameters", "confidence", "model_name",
        }
        return {key: output[key] for key in allowed if key in output}

    def _result_from_run(self, run: CompilerRun) -> dict[str, Any]:
        return {
            "run_id": run.run_id,
            "status": run.status,
            "counts": run.counts,
            "diagnostics": run.diagnostics,
            "output_hash": run.output_hash,
            "input_hash": run.input_hash,
            "reused_run": True,
        }


def _canonical(items: list[Any]) -> str:
    import json

    return json.dumps(items, ensure_ascii=False, sort_keys=True, default=str)
