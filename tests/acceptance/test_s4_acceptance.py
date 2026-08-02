"""S4 acceptance: full atomizer + evidence graph flow."""

from __future__ import annotations

from pathlib import Path

import pytest

from aes_knowledge.model import ReviewStatus, RunStatus
from tests.fixtures.knowledge_helpers import build_knowledge_harness


def test_s4_end_to_end_acceptance(tmp_path: Path) -> None:
    harness = build_knowledge_harness(tmp_path)
    compile_run = harness["compiler"].compile(harness["snapshot"])
    result = harness["atomizer"].atomize(compile_run.run.run_id)

    # 1) All accepted knowledge has sources.
    accepted = [atom for atom in result.atoms if atom.review_status is ReviewStatus.ACCEPTED]
    assert accepted
    for atom in accepted:
        sources = harness["knowledge_repository"].atom_sources(atom.knowledge_id)
        assert sources

    # 2) Model-generated content records provider/prompt (none here: deterministic).
    assert all(atom.generation_method.value == "DETERMINISTIC" for atom in result.atoms)

    # 3) Rejected atoms never enter the accepted index (none rejected here; check rule).
    from aes_knowledge.review import initial_review_status

    status, _reason, _rule = initial_review_status(
        generation_method="MODEL_ASSISTED", confidence=0.99, source_count=1
    )
    assert status is ReviewStatus.REVIEW_REQUIRED

    # 4) Every atom is traceable to original text.
    from aes_knowledge.evidence import TraceService

    trace = TraceService(
        harness["knowledge_repository"],
        harness["compiler_repository"],
    )
    for atom in accepted:
        traced = trace.trace(atom.knowledge_id)
        assert traced["traceable"] is True

    # 5) Evidence graph is valid.
    assert harness["atomizer"].graph.validate() == []
    assert harness["atomizer"].graph.repository.edges()

    # 6) Incremental run reuses unchanged atoms.
    harness["fixture"].write("book/chapter8.md", "# 第 8 章\n\n新增。\n")
    harness["fixture"].commit("add chapter8")
    snapshot2 = harness["mirror"].sync(harness["definition"]).snapshot
    compile2 = harness["compiler"].compile(snapshot2)
    second = harness["atomizer"].atomize(compile2.run.run_id)
    assert second.run.incremental is True
    assert second.run.reused_atom_ids
    assert second.run.status is RunStatus.COMPLETED

    harness["handle"].close()
