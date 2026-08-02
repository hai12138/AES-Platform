"""Evidence graph: nodes, edges, constraints, cycles."""

from __future__ import annotations

from pathlib import Path

import pytest

from aes_knowledge.evidence.graph import EvidenceGraph
from aes_knowledge.model import (
    EvidenceEdge,
    EvidenceEdgeType,
    EvidenceNode,
    EvidenceNodeType,
    ReviewStatus,
)
from aes_knowledge.storage.repository import KnowledgeRepository
from aes_storage.engine import build_sqlite_url, open_storage
from aes_storage.migrate import upgrade_to_head


@pytest.fixture
def graph(tmp_path: Path) -> EvidenceGraph:
    url = build_sqlite_url(tmp_path / "g.sqlite3")
    upgrade_to_head(url)
    handle = open_storage(url)
    yield EvidenceGraph(KnowledgeRepository(handle))
    handle.close()


def _node(node_id: str, node_type: EvidenceNodeType) -> EvidenceNode:
    return EvidenceNode(node_id=node_id, node_type=node_type, ref_id=node_id)


def test_valid_edge_created(graph: EvidenceGraph) -> None:
    graph.upsert_node(_node("snap", EvidenceNodeType.SOURCE_SNAPSHOT))
    graph.upsert_node(_node("file", EvidenceNodeType.SOURCE_FILE))
    graph.add_edge(
        EvidenceEdge(
            edge_id="e1",
            edge_type=EvidenceEdgeType.CONTAINS,
            from_node_id="snap",
            to_node_id="file",
            creator_version="1",
        )
    )
    assert graph.validate() == []


def test_dangling_edge_rejected(graph: EvidenceGraph) -> None:
    graph.upsert_node(_node("snap", EvidenceNodeType.SOURCE_SNAPSHOT))
    with pytest.raises(ValueError):
        graph.add_edge(
            EvidenceEdge(
                edge_id="e1",
                edge_type=EvidenceEdgeType.CONTAINS,
                from_node_id="snap",
                to_node_id="missing",
                creator_version="1",
            )
        )


def test_illegal_edge_combination_rejected(graph: EvidenceGraph) -> None:
    graph.upsert_node(_node("a", EvidenceNodeType.KNOWLEDGE_ATOM))
    graph.upsert_node(_node("b", EvidenceNodeType.SOURCE_SNAPSHOT))
    with pytest.raises(ValueError):
        graph.add_edge(
            EvidenceEdge(
                edge_id="e1",
                edge_type=EvidenceEdgeType.SUPERSEDES,
                from_node_id="a",
                to_node_id="b",
                creator_version="1",
            )
        )


def test_supersedes_cycle_rejected(graph: EvidenceGraph) -> None:
    for node_id in ("a", "b"):
        graph.upsert_node(_node(node_id, EvidenceNodeType.KNOWLEDGE_ATOM))
    graph.add_edge(
        EvidenceEdge(
            edge_id="e1",
            edge_type=EvidenceEdgeType.SUPERSEDES,
            from_node_id="a",
            to_node_id="b",
            creator_version="1",
        )
    )
    with pytest.raises(ValueError):
        graph.add_edge(
            EvidenceEdge(
                edge_id="e2",
                edge_type=EvidenceEdgeType.SUPERSEDES,
                from_node_id="b",
                to_node_id="a",
                creator_version="1",
            )
        )


def test_validate_reports_dangling_and_illegal(graph: EvidenceGraph) -> None:
    graph.upsert_node(_node("atom", EvidenceNodeType.KNOWLEDGE_ATOM))
    graph.upsert_node(_node("snap", EvidenceNodeType.SOURCE_SNAPSHOT))
    graph.repository.create_edge(
        EvidenceEdge(
            edge_id="bad",
            edge_type=EvidenceEdgeType.CONTAINS,
            from_node_id="atom",
            to_node_id="snap",
            creator_version="1",
            review_status=ReviewStatus.ACCEPTED,
        )
    )
    issues = graph.validate()
    assert any("illegal edge" in issue for issue in issues)
