"""Evidence Graph: nodes, edges, validation, cycles."""

from __future__ import annotations

from collections import defaultdict, deque
from typing import Any

from aes_knowledge.model import EvidenceEdge, EvidenceEdgeType, EvidenceNode, EvidenceNodeType
from aes_knowledge.storage.repository import KnowledgeRepository

# Allowed (from_type, edge_type) -> allowed to_types.
# Mirrors registry/architecture/evidence-edges.yaml (dual constraint).
ALLOWED_COMBOS: dict[tuple[EvidenceNodeType, EvidenceEdgeType], set[EvidenceNodeType]] = {
    (EvidenceNodeType.SOURCE_SNAPSHOT, EvidenceEdgeType.CONTAINS): {EvidenceNodeType.SOURCE_FILE},
    (EvidenceNodeType.SOURCE_FILE, EvidenceEdgeType.CONTAINS): {EvidenceNodeType.SOURCE_BLOCK},
    (EvidenceNodeType.COMPILE_RUN, EvidenceEdgeType.COMPILED_FROM): {EvidenceNodeType.SOURCE_SNAPSHOT},
    (EvidenceNodeType.COMPILE_RUN, EvidenceEdgeType.CONTAINS): {EvidenceNodeType.SOURCE_BLOCK},
    (EvidenceNodeType.SOURCE_BLOCK, EvidenceEdgeType.DERIVED_FROM): {EvidenceNodeType.SOURCE_FILE},
    (EvidenceNodeType.SOURCE_BLOCK, EvidenceEdgeType.CONTAINS): {EvidenceNodeType.SOURCE_BLOCK},
    (EvidenceNodeType.KNOWLEDGE_ATOM, EvidenceEdgeType.DERIVED_FROM): {
        EvidenceNodeType.SOURCE_BLOCK,
        EvidenceNodeType.COMPILE_RUN,
    },
    (EvidenceNodeType.ATOMIZATION_RUN, EvidenceEdgeType.COMPILED_FROM): {
        EvidenceNodeType.COMPILE_RUN
    },
    (EvidenceNodeType.ATOMIZATION_RUN, EvidenceEdgeType.CONTAINS): {
        EvidenceNodeType.KNOWLEDGE_ATOM
    },
    (EvidenceNodeType.KNOWLEDGE_ATOM, EvidenceEdgeType.SUPPORTS): {
        EvidenceNodeType.KNOWLEDGE_ATOM
    },
    (EvidenceNodeType.KNOWLEDGE_ATOM, EvidenceEdgeType.CONTRADICTS): {
        EvidenceNodeType.KNOWLEDGE_ATOM
    },
    (EvidenceNodeType.KNOWLEDGE_ATOM, EvidenceEdgeType.REFINES): {
        EvidenceNodeType.KNOWLEDGE_ATOM
    },
    (EvidenceNodeType.KNOWLEDGE_ATOM, EvidenceEdgeType.DUPLICATES): {
        EvidenceNodeType.KNOWLEDGE_ATOM
    },
    (EvidenceNodeType.KNOWLEDGE_ATOM, EvidenceEdgeType.RELATED_TO): {
        EvidenceNodeType.KNOWLEDGE_ATOM
    },
    (EvidenceNodeType.KNOWLEDGE_ATOM, EvidenceEdgeType.SUPERSEDES): {
        EvidenceNodeType.KNOWLEDGE_ATOM
    },
    (EvidenceNodeType.KNOWLEDGE_ATOM, EvidenceEdgeType.DECLARES_EXPERIMENT): {
        EvidenceNodeType.EXPERIMENT_DECLARATION
    },
    (EvidenceNodeType.KNOWLEDGE_ATOM, EvidenceEdgeType.REFERENCES_EXTERNAL): {
        EvidenceNodeType.EXTERNAL_REFERENCE
    },
    (EvidenceNodeType.SOURCE_BLOCK, EvidenceEdgeType.REFERENCES_EXTERNAL): {
        EvidenceNodeType.EXTERNAL_REFERENCE
    },
    (EvidenceNodeType.REVIEW_DECISION, EvidenceEdgeType.REVIEWED_AS): {
        EvidenceNodeType.KNOWLEDGE_ATOM
    },
    (EvidenceNodeType.EXPERIMENT_DECLARATION, EvidenceEdgeType.CONTAINS): {
        EvidenceNodeType.SOURCE_BLOCK
    },
    # ---- ADR-0004: S5 experiment domain ----
    (EvidenceNodeType.EXPERIMENT, EvidenceEdgeType.DECLARED_BY): {
        EvidenceNodeType.EXPERIMENT_DECLARATION
    },
    (EvidenceNodeType.EXPERIMENT_VERSION, EvidenceEdgeType.REGISTERED_FROM): {
        EvidenceNodeType.EXPERIMENT_DECLARATION
    },
    (EvidenceNodeType.EXPERIMENT_VERSION, EvidenceEdgeType.VERSION_OF): {
        EvidenceNodeType.EXPERIMENT
    },
    (EvidenceNodeType.EXPERIMENT_RUN, EvidenceEdgeType.EXECUTED_AS): {
        EvidenceNodeType.EXPERIMENT
    },
    (EvidenceNodeType.EXPERIMENT_RUN, EvidenceEdgeType.PRODUCED): {
        EvidenceNodeType.EVIDENCE_ARTIFACT
    },
    (EvidenceNodeType.EXPERIMENT_RESULT, EvidenceEdgeType.MEASURED_BY): {
        EvidenceNodeType.EVIDENCE_ARTIFACT
    },
    (EvidenceNodeType.EXPERIMENT_RESULT, EvidenceEdgeType.EVALUATED_BY): {
        EvidenceNodeType.REVIEW_DECISION
    },
    (EvidenceNodeType.EXPERIMENT_RESULT, EvidenceEdgeType.PASSED_GATE): {
        EvidenceNodeType.EXPERIMENT_GATE
    },
    (EvidenceNodeType.EXPERIMENT_RESULT, EvidenceEdgeType.FAILED_GATE): {
        EvidenceNodeType.EXPERIMENT_GATE
    },
    (EvidenceNodeType.EXPERIMENT_RUN, EvidenceEdgeType.RUN_IN): {
        EvidenceNodeType.ENVIRONMENT
    },
    (EvidenceNodeType.EXPERIMENT, EvidenceEdgeType.CONTAINS): {
        EvidenceNodeType.EXPERIMENT_VERSION,
        EvidenceNodeType.EXPERIMENT_RUN,
    },
    (EvidenceNodeType.EXPERIMENT_RUN, EvidenceEdgeType.CONTAINS): {
        EvidenceNodeType.EXPERIMENT_RESULT
    },
    (EvidenceNodeType.EXPERIMENT_VERSION, EvidenceEdgeType.CONTAINS): {
        EvidenceNodeType.EXPERIMENT_GATE
    },
    (EvidenceNodeType.EXPERIMENT_RUN, EvidenceEdgeType.SUPPORTS): {
        EvidenceNodeType.KNOWLEDGE_ATOM,
        EvidenceNodeType.EXPERIMENT_DECLARATION,
    },
    (EvidenceNodeType.EXPERIMENT, EvidenceEdgeType.SUPPORTS): {
        EvidenceNodeType.KNOWLEDGE_ATOM
    },
    (EvidenceNodeType.EXPERIMENT_RUN, EvidenceEdgeType.CONTRADICTS): {
        EvidenceNodeType.KNOWLEDGE_ATOM
    },
    (EvidenceNodeType.EXPERIMENT_RESULT, EvidenceEdgeType.SUPPORTS): {
        EvidenceNodeType.KNOWLEDGE_ATOM
    },
    (EvidenceNodeType.EXPERIMENT_RESULT, EvidenceEdgeType.CONTRADICTS): {
        EvidenceNodeType.KNOWLEDGE_ATOM,
        EvidenceNodeType.EXPERIMENT_DECLARATION,
    },
    (EvidenceNodeType.EXPERIMENT_RUN, EvidenceEdgeType.VERIFIES): {
        EvidenceNodeType.EXPERIMENT_DECLARATION,
        EvidenceNodeType.KNOWLEDGE_ATOM,
    },
    (EvidenceNodeType.EXPERIMENT_RUN, EvidenceEdgeType.PARTIALLY_VERIFIES): {
        EvidenceNodeType.EXPERIMENT_DECLARATION,
        EvidenceNodeType.KNOWLEDGE_ATOM,
    },
    (EvidenceNodeType.EXPERIMENT_RUN, EvidenceEdgeType.INVALIDATES): {
        EvidenceNodeType.EXPERIMENT_DECLARATION,
        EvidenceNodeType.KNOWLEDGE_ATOM,
    },
    (EvidenceNodeType.EXPERIMENT_VERSION, EvidenceEdgeType.SUPERSEDES): {
        EvidenceNodeType.EXPERIMENT_VERSION
    },
    (EvidenceNodeType.EXPERIMENT_RESULT, EvidenceEdgeType.SUPERSEDES): {
        EvidenceNodeType.EXPERIMENT_RESULT
    },
    (EvidenceNodeType.REVIEW_DECISION, EvidenceEdgeType.REVIEWED_AS): {
        EvidenceNodeType.KNOWLEDGE_ATOM,
        EvidenceNodeType.EXPERIMENT,
        EvidenceNodeType.EXPERIMENT_RESULT,
    },
    # ---- ADR-0005: S6 standards governance domain ----
    (EvidenceNodeType.KNOWLEDGE_ATOM, EvidenceEdgeType.PROPOSES): {
        EvidenceNodeType.RULE_CANDIDATE
    },
    (EvidenceNodeType.EXPERIMENT_RESULT, EvidenceEdgeType.PROPOSES): {
        EvidenceNodeType.RULE_CANDIDATE
    },
    (EvidenceNodeType.RULE_CANDIDATE, EvidenceEdgeType.DERIVED_FROM): {
        EvidenceNodeType.KNOWLEDGE_ATOM,
        EvidenceNodeType.EXPERIMENT_RESULT,
        EvidenceNodeType.EXPERIMENT_RUN,
    },
    (EvidenceNodeType.STANDARD_RULE, EvidenceEdgeType.DERIVED_FROM): {
        EvidenceNodeType.RULE_CANDIDATE
    },
    (EvidenceNodeType.RULE_CANDIDATE, EvidenceEdgeType.PROMOTED_TO): {
        EvidenceNodeType.STANDARD_RULE
    },
    (EvidenceNodeType.STANDARD_RULE_VERSION, EvidenceEdgeType.VERSION_OF): {
        EvidenceNodeType.STANDARD_RULE
    },
    (EvidenceNodeType.STANDARD_RULE, EvidenceEdgeType.APPLIES_TO): {
        EvidenceNodeType.PROFILE
    },
    (EvidenceNodeType.STANDARD_RULE, EvidenceEdgeType.INCLUDED_IN): {
        EvidenceNodeType.STANDARD_SNAPSHOT
    },
    (EvidenceNodeType.PROFILE, EvidenceEdgeType.INCLUDED_IN): {
        EvidenceNodeType.STANDARD_SNAPSHOT
    },
    (EvidenceNodeType.STANDARD_RULE, EvidenceEdgeType.REQUIRES): {
        EvidenceNodeType.STANDARD_RULE
    },
    (EvidenceNodeType.STANDARD_RULE, EvidenceEdgeType.CONFLICTS_WITH): {
        EvidenceNodeType.STANDARD_RULE
    },
    (EvidenceNodeType.STANDARD_RULE, EvidenceEdgeType.EXEMPTED_BY): {
        EvidenceNodeType.EXCEPTION
    },
    (EvidenceNodeType.STANDARD_RULE, EvidenceEdgeType.RELEASED_IN): {
        EvidenceNodeType.STANDARD_RELEASE
    },
    (EvidenceNodeType.STANDARD_RULE, EvidenceEdgeType.SUPERSEDES): {
        EvidenceNodeType.STANDARD_RULE
    },
    (EvidenceNodeType.RULE_CANDIDATE, EvidenceEdgeType.SUPERSEDES): {
        EvidenceNodeType.RULE_CANDIDATE
    },
    (EvidenceNodeType.STANDARD_RULE_VERSION, EvidenceEdgeType.SUPERSEDES): {
        EvidenceNodeType.STANDARD_RULE_VERSION
    },
    (EvidenceNodeType.STANDARD_RULE, EvidenceEdgeType.CONTRADICTS): {
        EvidenceNodeType.STANDARD_RULE
    },
    (EvidenceNodeType.GOVERNANCE_REVIEW, EvidenceEdgeType.REVIEWED_AS): {
        EvidenceNodeType.RULE_CANDIDATE,
        EvidenceNodeType.STANDARD_RULE,
    },
    (EvidenceNodeType.STANDARD_RELEASE, EvidenceEdgeType.CONTAINS): {
        EvidenceNodeType.STANDARD_RULE_VERSION,
        EvidenceNodeType.PROFILE,
        EvidenceNodeType.STANDARD_SNAPSHOT,
    },
    (EvidenceNodeType.STANDARD_SNAPSHOT, EvidenceEdgeType.CONTAINS): {
        EvidenceNodeType.STANDARD_RULE,
        EvidenceNodeType.PROFILE,
    },
}

CYCLE_EDGE_TYPES = {
    EvidenceEdgeType.SUPERSEDES,
    EvidenceEdgeType.REFINES,
    EvidenceEdgeType.DUPLICATES,
}


def allowed_edge_combos() -> dict[tuple[str, str], list[str]]:
    return {
        (from_type.value, edge.value): sorted(to.value for to in targets)
        for (from_type, edge), targets in ALLOWED_COMBOS.items()
    }


class EvidenceGraph:
    def __init__(self, repository: KnowledgeRepository) -> None:
        self.repository = repository

    def upsert_node(self, node: EvidenceNode) -> None:
        self.repository.upsert_node(node)

    def add_edge(self, edge: EvidenceEdge) -> None:
        self._validate_edge(edge)
        self.repository.create_edge(edge)

    def _validate_edge(self, edge: EvidenceEdge) -> None:
        from_node = self.repository.get_node(edge.from_node_id)
        to_node = self.repository.get_node(edge.to_node_id)
        if from_node is None:
            raise ValueError(f"dangling edge: from node {edge.from_node_id} does not exist")
        if to_node is None:
            raise ValueError(f"dangling edge: to node {edge.to_node_id} does not exist")
        allowed = ALLOWED_COMBOS.get((from_node.node_type, edge.edge_type))
        if allowed is None or to_node.node_type not in allowed:
            raise ValueError(
                f"illegal edge combination: {from_node.node_type.value} "
                f"-{edge.edge_type.value}-> {to_node.node_type.value}"
            )
        if edge.edge_type in CYCLE_EDGE_TYPES and self._creates_cycle(
            edge.from_node_id, edge.to_node_id, edge.edge_type
        ):
            raise ValueError(f"cycle detected for {edge.edge_type.value}: {edge.from_node_id} -> {edge.to_node_id}")

    def _creates_cycle(
        self,
        from_node_id: str,
        to_node_id: str,
        edge_type: EvidenceEdgeType,
    ) -> bool:
        """True if adding from->to of this type creates a cycle among these edges."""
        adjacency: dict[str, list[str]] = defaultdict(list)
        for existing in self.repository.edges():
            if existing["edge_type"] != edge_type.value:
                continue
            adjacency[existing["from_node_id"]].append(existing["to_node_id"])
        adjacency[from_node_id].append(to_node_id)
        return _has_path(to_node_id, from_node_id, adjacency)

    def validate(self) -> list[str]:
        issues: list[str] = []
        for edge in self.repository.edges():
            from_node = self.repository.get_node(edge["from_node_id"])
            to_node = self.repository.get_node(edge["to_node_id"])
            if from_node is None:
                issues.append(f"dangling from_node {edge['from_node_id']}")
                continue
            if to_node is None:
                issues.append(f"dangling to_node {edge['to_node_id']}")
                continue
            allowed = ALLOWED_COMBOS.get((from_node.node_type, EvidenceEdgeType(edge["edge_type"])))
            if allowed is None or to_node.node_type not in allowed:
                issues.append(
                    f"illegal edge {from_node.node_type.value} -{edge['edge_type']}-> "
                    f"{to_node.node_type.value}"
                )
        for edge_type in CYCLE_EDGE_TYPES:
            adjacency: dict[str, list[str]] = defaultdict(list)
            for edge in self.repository.edges():
                if edge["edge_type"] != edge_type.value:
                    continue
                adjacency[edge["from_node_id"]].append(edge["to_node_id"])
            for node_id in list(adjacency):
                if any(
                    _has_path(neighbor, node_id, adjacency)
                    for neighbor in adjacency.get(node_id, [])
                ):
                    issues.append(f"cycle in {edge_type.value} involving {node_id}")
                    break
        return issues


def _has_path(start: str, target: str, adjacency: dict[str, list[str]]) -> bool:
    queue: deque[str] = deque([start])
    seen: set[str] = set()
    while queue:
        current = queue.popleft()
        if current in seen:
            continue
        seen.add(current)
        if current == target:
            return True
        for neighbor in adjacency.get(current, []):
            if neighbor not in seen:
                queue.append(neighbor)
    return False
