"""Capability graph built from detections (static evidence only)."""

from __future__ import annotations

from dataclasses import dataclass, field

from aes_inspector.model.enums import (
    CapabilityEdgeType,
    CapabilityNodeType,
    DetectionStatus,
)
from aes_inspector.model.types import CapabilityEdge, CapabilityNode, Detection
from aes_inspector.util import stable_hash


CAPABILITY_NODE_MAP: dict[str, CapabilityNodeType] = {
    "language": CapabilityNodeType.LANGUAGE,
    "framework": CapabilityNodeType.FRAMEWORK,
    "agent": CapabilityNodeType.AGENT,
    "agent-framework": CapabilityNodeType.AGENT,
    "prompt": CapabilityNodeType.PROMPT,
    "model-provider": CapabilityNodeType.MODEL_PROVIDER,
    "provider": CapabilityNodeType.MODEL_PROVIDER,
    "tool": CapabilityNodeType.TOOL,
    "mcp:server": CapabilityNodeType.MCP_SERVER,
    "mcp:client": CapabilityNodeType.MCP_CLIENT,
    "mcp:config": CapabilityNodeType.MCP_SERVER,
    "rag": CapabilityNodeType.RAG_PIPELINE,
    "memory": CapabilityNodeType.MEMORY,
    "vector": CapabilityNodeType.VECTOR_STORE,
    "database": CapabilityNodeType.DATABASE,
    "state": CapabilityNodeType.STATE_STORE,
    "topology": CapabilityNodeType.AGENT,
    "evaluation": CapabilityNodeType.EVALUATION_SUITE,
    "testing": CapabilityNodeType.EVALUATION_SUITE,
    "observability": CapabilityNodeType.OBSERVABILITY_BACKEND,
    "deployment": CapabilityNodeType.DEPLOYMENT_TARGET,
    "ci": CapabilityNodeType.CI_PIPELINE,
    "security": CapabilityNodeType.SECURITY_CONTROL,
    "tooling": CapabilityNodeType.FRAMEWORK,
    "docs": CapabilityNodeType.PROJECT,
    "config": CapabilityNodeType.PROJECT,
}


@dataclass(frozen=True)
class CapabilityGraph:
    project_id: str
    nodes: list[CapabilityNode] = field(default_factory=list)
    edges: list[CapabilityEdge] = field(default_factory=list)

    def validate(self) -> list[str]:
        """No dangling nodes; every edge endpoint must exist."""
        node_ids = {node.node_id for node in self.nodes}
        issues: list[str] = []
        for edge in self.edges:
            if edge.from_node_id not in node_ids:
                issues.append(f"edge {edge.edge_id}: dangling from {edge.from_node_id}")
            if edge.to_node_id not in node_ids:
                issues.append(f"edge {edge.edge_id}: dangling to {edge.to_node_id}")
        return issues


class CapabilityGraphBuilder:
    """Build a project capability graph from detector detections."""

    def build(
        self,
        project_id: str,
        detections: list[Detection],
    ) -> CapabilityGraph:
        nodes: dict[str, CapabilityNode] = {}
        node_files: dict[str, set[str]] = {}
        for detection in detections:
            if detection.status not in {
                DetectionStatus.DETECTED,
                DetectionStatus.PARTIALLY_DETECTED,
            }:
                continue
            capability = detection.capability
            node_type = self._node_type(capability)
            node_id = f"cap:{node_type.value}:{capability}"
            existing = nodes.get(node_id)
            if existing is None:
                nodes[node_id] = CapabilityNode(
                    node_id=node_id,
                    node_type=node_type,
                    label=capability,
                    evidence=detection.evidence,
                    confidence=detection.confidence,
                    files=list(detection.files),
                )
                node_files[node_id] = set(detection.files)
            else:
                node_files[node_id].update(detection.files)
                if detection.confidence > existing.confidence:
                    nodes[node_id] = CapabilityNode(
                        node_id=node_id,
                        node_type=node_type,
                        label=capability,
                        evidence=detection.evidence,
                        confidence=detection.confidence,
                        files=sorted(node_files[node_id]),
                    )
        edges: list[CapabilityEdge] = []
        # Co-occurrence edges: two capabilities sharing a file -> USES.
        node_ids = list(nodes)
        for i, first in enumerate(node_ids):
            for second in node_ids[i + 1 :]:
                shared = node_files[first] & node_files[second]
                if not shared:
                    continue
                edge_id = "edge-" + stable_hash(first, second, "|".join(sorted(shared)), length=16)
                edges.append(
                    CapabilityEdge(
                        edge_id=edge_id,
                        edge_type=CapabilityEdgeType.USES,
                        from_node_id=first,
                        to_node_id=second,
                        evidence=f"co-occurrence in files: {', '.join(sorted(shared)[:3])}",
                        confidence=0.7,
                        files=sorted(shared)[:5],
                    )
                )
        # PROJECT node with DECLARES edges to every capability.
        project_node_id = f"cap:{CapabilityNodeType.PROJECT.value}:project"
        nodes[project_node_id] = CapabilityNode(
            node_id=project_node_id,
            node_type=CapabilityNodeType.PROJECT,
            label="project",
            evidence="project root",
            confidence=1.0,
        )
        for node_id in list(nodes):
            if node_id == project_node_id:
                continue
            edges.append(
                CapabilityEdge(
                    edge_id="edge-" + stable_hash(project_node_id, node_id, length=16),
                    edge_type=CapabilityEdgeType.DECLARES,
                    from_node_id=project_node_id,
                    to_node_id=node_id,
                    evidence="detector detection",
                    confidence=nodes[node_id].confidence,
                )
            )
        graph = CapabilityGraph(project_id=project_id, nodes=list(nodes.values()), edges=edges)
        return graph

    @staticmethod
    def _node_type(capability: str) -> CapabilityNodeType:
        key = capability.split(":", 1)[0] if ":" in capability else capability
        return CAPABILITY_NODE_MAP.get(key, CapabilityNodeType.FRAMEWORK)
