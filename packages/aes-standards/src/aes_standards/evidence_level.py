"""Structured Evidence Level calculation (E0-E4)."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from aes_standards.model import EvidenceAssessment, EvidenceLevel


class EvidenceLevelCalculator:
    """Computes Evidence Level from accepted atoms and reviewed experiment results.

    Rules:
    * single model-generated atom never elevates beyond E0;
    * exit code 0 alone never counts as E3;
    * only PASSED results with all blocking gates passed and artifacts count as E3;
    * PARTIAL/INCONCLUSIVE/NOT_REPRODUCIBLE never count as E3;
    * repeated runs of one experiment never count as multiple project validations;
    * E4 requires explicit project-validation records (produced by later stages).
    """

    def assess(
        self,
        *,
        atoms: list[dict[str, Any]],
        experiments: list[dict[str, Any]],
        project_validations: list[dict[str, Any]] | None = None,
    ) -> EvidenceAssessment:
        atom_sources: list[str] = []
        deterministic_count = 0
        model_only = True
        for atom in atoms:
            atom_id = str(atom.get("knowledge_id") or atom.get("id") or "")
            if atom_id:
                atom_sources.append(atom_id)
            if atom.get("generation_method") == "DETERMINISTIC" or atom.get(
                "generation_method"
            ) == "MANUAL":
                deterministic_count += 1
                model_only = False
        if not atoms:
            model_only = False

        experiment_sources: list[str] = []
        passed_local: list[dict[str, Any]] = []
        attempted: list[dict[str, Any]] = []
        for experiment in experiments:
            experiment_id = str(
                experiment.get("result_id") or experiment.get("experiment_id") or ""
            )
            if experiment_id:
                experiment_sources.append(experiment_id)
            status = str(experiment.get("status", ""))
            if status in ("PARTIAL",):
                attempted.append(experiment)
            if status == "PASSED":
                gates = experiment.get("gate_results") or experiment.get("gate_results_passed") or []
                if isinstance(gates, list):
                    blocking_all_passed = all(
                        bool(gate.get("passed"))
                        for gate in gates
                        if bool(gate.get("blocking", True))
                    )
                else:
                    blocking_all_passed = bool(gates)
                artifacts = experiment.get("artifacts") or []
                if blocking_all_passed and artifacts:
                    passed_local.append(experiment)

        project_validations = project_validations or []
        project_validation_count = len(
            [p for p in project_validations if p.get("validated") is not False]
        )

        detail: dict[str, Any] = {
            "atom_sources": atom_sources,
            "deterministic_atom_count": deterministic_count,
            "experiment_sources": experiment_sources,
            "passed_local_experiments": [e.get("result_id") for e in passed_local],
            "attempted_experiments": [e.get("result_id") for e in attempted],
            "project_validation_count": project_validation_count,
            "model_only_atoms": model_only,
        }

        if project_validation_count >= 2 and passed_local:
            level = EvidenceLevel.E4
        elif passed_local:
            level = EvidenceLevel.E3
        elif attempted:
            level = EvidenceLevel.E2
        elif deterministic_count >= 2 and not model_only:
            level = EvidenceLevel.E1
        elif atoms:
            level = EvidenceLevel.E0
        else:
            level = EvidenceLevel.E0

        if model_only and not passed_local and not project_validations:
            level = EvidenceLevel.E0

        return EvidenceAssessment(
            evidence_level=level,
            atom_sources=atom_sources,
            experiment_sources=experiment_sources,
            project_validation_count=project_validation_count,
            detail=detail,
            review_status="GENERATED",
            calculated_at=datetime.now().astimezone().replace(tzinfo=None),
        )
