"""S4 integration: atomization pipeline, idempotency, model-assisted, failure."""

from __future__ import annotations

from pathlib import Path

import pytest

from aes_knowledge.atomizer import AtomizerError
from aes_knowledge.model import GenerationMethod, ReviewStatus, RunStatus
from tests.fixtures.knowledge_helpers import (
    FakeExtractionProvider,
    build_knowledge_harness,
)


@pytest.fixture
def harness(tmp_path: Path):
    h = build_knowledge_harness(tmp_path)
    compile_run = h["compiler"].compile(h["snapshot"])
    h["compile_run"] = compile_run.run
    yield h
    h["handle"].close()


def test_atomization_completes_with_lifecycle(harness: dict) -> None:
    result = harness["atomizer"].atomize(harness["compile_run"].run_id)
    assert result.run.status is RunStatus.COMPLETED
    assert result.run.counts["created"] == len(result.atoms)
    assert result.run.output_hash
    assert result.atoms
    # Every atom has structured sources and a stable id.
    for atom in result.atoms:
        assert atom.knowledge_id.startswith("KA-")
        assert atom.source_blocks
        assert atom.content_hash
        assert atom.review_status in (
            ReviewStatus.ACCEPTED,
            ReviewStatus.REVIEW_REQUIRED,
            ReviewStatus.REJECTED,
        )
    # Model-free run: all deterministic.
    assert all(atom.generation_method is GenerationMethod.DETERMINISTIC for atom in result.atoms)
    # Accepted atoms carry the auto rule decision.
    accepted = [atom for atom in result.atoms if atom.review_status is ReviewStatus.ACCEPTED]
    assert accepted
    decisions = harness["knowledge_repository"].decisions_for_atom(accepted[0].knowledge_id)
    assert decisions and decisions[0]["reviewer_type"] == "AUTO_RULE"


def test_atomization_is_idempotent_and_full_rebuild_deterministic(harness: dict) -> None:
    first = harness["atomizer"].atomize(harness["compile_run"].run_id)
    again = harness["atomizer"].atomize(harness["compile_run"].run_id)
    assert again.run.run_id == first.run.run_id
    rebuilt = harness["atomizer"].atomize(harness["compile_run"].run_id, full_rebuild=True)
    assert rebuilt.run.run_id != first.run.run_id
    assert rebuilt.run.output_hash == first.run.output_hash
    assert {atom.knowledge_id for atom in rebuilt.atoms} == {
        atom.knowledge_id for atom in first.atoms
    }


def test_atomization_refuses_unusable_compile_run(harness: dict) -> None:
    with pytest.raises(AtomizerError):
        harness["atomizer"].atomize("missing-run-id")


def test_model_assisted_run_records_provider(tmp_path: Path) -> None:
    provider = FakeExtractionProvider()
    harness = build_knowledge_harness(tmp_path, provider=provider)
    compile_run = harness["compiler"].compile(harness["snapshot"])
    result = harness["atomizer"].atomize(compile_run.run.run_id)
    model_atoms = [
        atom
        for atom in result.atoms
        if atom.generation_method is GenerationMethod.MODEL_ASSISTED
    ]
    assert model_atoms
    for atom in model_atoms:
        assert atom.model_provider == "fake-provider"
        assert atom.prompt_version
        assert atom.review_status is ReviewStatus.REVIEW_REQUIRED
    harness["handle"].close()


def test_atomization_failure_marks_run_failed(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    harness = build_knowledge_harness(tmp_path)
    compile_run = harness["compiler"].compile(harness["snapshot"])

    def _boom(*args: object, **kwargs: object) -> None:
        raise RuntimeError("simulated persist failure")

    monkeypatch.setattr(harness["knowledge_repository"], "persist_atomization", _boom)
    with pytest.raises(RuntimeError):
        harness["atomizer"].atomize(compile_run.run.run_id)
    run = harness["knowledge_repository"].latest_run_for_compile_run(compile_run.run.run_id)
    assert run is not None and run.status is RunStatus.FAILED
    harness["handle"].close()
