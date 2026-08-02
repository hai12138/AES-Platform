"""S4 traceability queries and review lifecycle."""

from __future__ import annotations

from pathlib import Path

import pytest

from aes_knowledge.evidence import TraceService
from aes_knowledge.model import ReviewStatus
from tests.fixtures.knowledge_helpers import build_knowledge_harness


@pytest.fixture
def harness(tmp_path: Path):
    h = build_knowledge_harness(tmp_path)
    compile_run = h["compiler"].compile(h["snapshot"])
    h["atomizer"].atomize(compile_run.run.run_id)
    h["compile_run"] = compile_run.run
    yield h
    h["handle"].close()


def test_trace_accepted_atom_to_source(harness: dict) -> None:
    trace = TraceService(
        harness["knowledge_repository"],
        harness["compiler_repository"],
    )
    atoms = harness["knowledge_repository"].list_atoms(status="ACCEPTED")
    assert atoms
    result = trace.trace(atoms[0].knowledge_id)
    assert result["traceable"] is True
    assert result["source_blocks"]
    first = result["source_blocks"][0]
    assert first["file_path"]
    assert first["source_location"]
    assert first["snapshot_id"]


def test_atoms_for_block_and_compile_run(harness: dict) -> None:
    trace = TraceService(
        harness["knowledge_repository"],
        harness["compiler_repository"],
    )
    atoms = harness["knowledge_repository"].list_atoms()
    source = harness["knowledge_repository"].atom_sources(atoms[0].knowledge_id)
    by_block = trace.atoms_for_block(source[0]["source_block_id"])
    assert by_block
    by_run = trace.atoms_for_compile_run(harness["compile_run"].run_id)
    assert by_run


def test_evidence_path_and_validate(harness: dict) -> None:
    from collections import deque

    graph = harness["atomizer"].graph
    edges = graph.repository.edges()
    assert edges
    assert graph.validate() == []
    start = edges[0]["from_node_id"]
    target = edges[0]["to_node_id"]
    adjacency = {}
    for edge in edges:
        adjacency.setdefault(edge["from_node_id"], []).append(edge["to_node_id"])
    queue: deque[list[str]] = deque([[start]])
    seen = {start}
    path: list[str] = []
    while queue:
        current_path = queue.popleft()
        node = current_path[-1]
        if node == target:
            path = current_path
            break
        for neighbor in adjacency.get(node, []):
            if neighbor not in seen:
                seen.add(neighbor)
                queue.append(current_path + [neighbor])
    assert path


def test_accept_reject_and_queue(harness: dict) -> None:
    atomizer = harness["atomizer"]
    queue = atomizer.review_queue()
    assert queue
    target = queue[0]["atom_id"]
    accepted = atomizer.accept(target, "人工确认")
    assert accepted.review_status is ReviewStatus.ACCEPTED
    decisions = harness["knowledge_repository"].decisions_for_atom(target)
    assert decisions[-1]["reviewer_type"] == "HUMAN"
    rejected = atomizer.reject(target, "证据不足")
    assert rejected.review_status is ReviewStatus.REJECTED
    assert atomizer.review_queue(status="PENDING") != []
