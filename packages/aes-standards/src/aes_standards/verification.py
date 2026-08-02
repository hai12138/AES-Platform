"""Verification Spec generation for rule candidates (S6)."""

from __future__ import annotations

from typing import Any

from aes_standards.model import VerificationSpec, VerificationType


def default_verification_spec(atom_type: str, *, category: str = "") -> VerificationSpec:
    """Deterministic default verification spec from knowledge type."""
    if atom_type in ("Constraint", "Metric", "Procedure", "Checklist"):
        return VerificationSpec(
            verification_type=VerificationType.STATIC,
            validator_capability="aes-inspector",
            inputs=["project-source"],
            expected_evidence="file+line evidence",
            pass_condition="structure/config matches the requirement",
            fail_condition="structure/config violates the requirement",
            review_condition="ambiguous match requires human review",
            false_positive_risks=["regex-only matches"],
            false_negative_risks=["dynamic behavior not visible statically"],
        )
    if atom_type in ("ExperimentClaim", "EvidenceClaim"):
        return VerificationSpec(
            verification_type=VerificationType.RUNTIME,
            validator_capability="aes-evaluation",
            inputs=["experiment-run"],
            expected_evidence="gate results + artifacts",
            pass_condition="all blocking gates passed",
            fail_condition="any blocking gate failed",
            review_condition="missing core metrics",
            false_positive_risks=["environment flakiness"],
            false_negative_risks=["coverage gaps"],
        )
    if atom_type in ("Principle", "DecisionGuide", "OpenQuestion"):
        return VerificationSpec(
            verification_type=VerificationType.SEMANTIC,
            validator_capability="semantic-reviewer",
            inputs=["project-context"],
            expected_evidence="reviewed semantic opinion",
            pass_condition="semantic review confirms alignment",
            fail_condition="semantic review finds contradiction",
            review_condition="semantic opinion is not deterministic",
            false_positive_risks=["model bias"],
            false_negative_risks=["model blind spots"],
        )
    return VerificationSpec(
        verification_type=VerificationType.MANUAL,
        validator_capability="",
        inputs=[],
        expected_evidence="human review record",
        pass_condition="human reviewer confirms compliance",
        fail_condition="human reviewer rejects compliance",
        review_condition="review pending",
    )
