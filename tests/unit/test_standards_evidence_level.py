"""Unit tests: evidence level calculator (E0-E4)."""

from __future__ import annotations

from aes_standards.evidence_level import EvidenceLevelCalculator
from aes_standards.model import EvidenceLevel


def _atom(atom_id: str, *, method: str = "DETERMINISTIC") -> dict:
    return {
        "knowledge_id": atom_id,
        "generation_method": method,
        "source_count": 1,
    }


def _experiment(result_id: str, status: str, *, gates_passed: bool = True, artifacts: int = 1) -> dict:
    return {
        "result_id": result_id,
        "status": status,
        "gate_results": [
            {"gate_id": "g1", "passed": gates_passed, "blocking": True}
        ],
        "artifacts": [f"art-{i}" for i in range(artifacts)],
    }


def test_single_model_atom_stays_e0() -> None:
    calculator = EvidenceLevelCalculator()
    assessment = calculator.assess(
        atoms=[_atom("KA-1", method="MODEL_ASSISTED")],
        experiments=[],
    )
    assert assessment.evidence_level is EvidenceLevel.E0


def test_two_deterministic_atoms_e1() -> None:
    calculator = EvidenceLevelCalculator()
    assessment = calculator.assess(
        atoms=[_atom("KA-1"), _atom("KA-2")],
        experiments=[],
    )
    assert assessment.evidence_level is EvidenceLevel.E1


def test_partial_experiment_is_e2() -> None:
    calculator = EvidenceLevelCalculator()
    assessment = calculator.assess(
        atoms=[_atom("KA-1")],
        experiments=[_experiment("RES-1", "PARTIAL")],
    )
    assert assessment.evidence_level is EvidenceLevel.E2


def test_passed_experiment_with_gates_and_artifacts_is_e3() -> None:
    calculator = EvidenceLevelCalculator()
    assessment = calculator.assess(
        atoms=[_atom("KA-1")],
        experiments=[_experiment("RES-1", "PASSED")],
    )
    assert assessment.evidence_level is EvidenceLevel.E3


def test_exit_code_zero_alone_is_not_e3() -> None:
    calculator = EvidenceLevelCalculator()
    assessment = calculator.assess(
        atoms=[_atom("KA-1")],
        experiments=[_experiment("RES-1", "PASSED", gates_passed=False, artifacts=0)],
    )
    assert assessment.evidence_level is not EvidenceLevel.E3


def test_inconclusive_and_failed_never_e3() -> None:
    calculator = EvidenceLevelCalculator()
    for status in ("INCONCLUSIVE", "NOT_REPRODUCIBLE", "FAILED"):
        assessment = calculator.assess(
            atoms=[_atom("KA-1")],
            experiments=[_experiment("RES-1", status)],
        )
        assert assessment.evidence_level is not EvidenceLevel.E3, status


def test_repeated_runs_do_not_raise_e4() -> None:
    calculator = EvidenceLevelCalculator()
    assessment = calculator.assess(
        atoms=[_atom("KA-1")],
        experiments=[_experiment("RES-1", "PASSED"), _experiment("RES-2", "PASSED")],
    )
    assert assessment.evidence_level is EvidenceLevel.E3
    assert assessment.project_validation_count == 0


def test_project_validations_can_reach_e4() -> None:
    calculator = EvidenceLevelCalculator()
    assessment = calculator.assess(
        atoms=[_atom("KA-1")],
        experiments=[_experiment("RES-1", "PASSED")],
        project_validations=[{"validated": True}, {"validated": True}],
    )
    assert assessment.evidence_level is EvidenceLevel.E4
