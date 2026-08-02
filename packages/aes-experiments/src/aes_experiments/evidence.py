"""Experiment-domain Evidence Graph integration (ADR-0004).

The evidence_nodes / evidence_edges tables are shared storage created by the
central Alembic chain (0004).  aes-experiments must not depend on
aes-knowledge (module-dependencies.yaml), so this module writes to those
tables with parameterized SQL and enforces the ADR-0004 allowed-combination
matrix locally (dual constraint with registry/architecture/evidence-edges.yaml).
"""

from __future__ import annotations

import json
import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import text

from aes_storage.engine import StorageHandle

EXPERIMENTS_VERSION = "0.1.0"


def _now() -> datetime:
    return datetime.now().astimezone().replace(tzinfo=None)


def _dumps(data: Any) -> str:
    return json.dumps(data, ensure_ascii=False, sort_keys=True, default=str)


# Allowed (from_type, edge_type) -> allowed to_types for the experiment domain
# (ADR-0004).  Mirrors registry/architecture/evidence-edges.yaml; a contract
# test asserts the two stay in sync.
EXPERIMENT_EDGE_COMBOS: dict[tuple[str, str], set[str]] = {
    ("Experiment", "DECLARED_BY"): {"ExperimentDeclaration"},
    ("ExperimentVersion", "REGISTERED_FROM"): {"ExperimentDeclaration"},
    ("ExperimentVersion", "VERSION_OF"): {"Experiment"},
    ("ExperimentRun", "EXECUTED_AS"): {"Experiment"},
    ("ExperimentRun", "PRODUCED"): {"EvidenceArtifact"},
    ("ExperimentResult", "MEASURED_BY"): {"EvidenceArtifact"},
    ("ExperimentResult", "EVALUATED_BY"): {"ReviewDecision"},
    ("ExperimentResult", "PASSED_GATE"): {"ExperimentGate"},
    ("ExperimentResult", "FAILED_GATE"): {"ExperimentGate"},
    ("ExperimentRun", "RUN_IN"): {"Environment"},
    ("Experiment", "CONTAINS"): {"ExperimentVersion", "ExperimentRun"},
    ("ExperimentDeclaration", "CONTAINS"): {"SourceBlock"},
    ("ExperimentRun", "CONTAINS"): {"ExperimentResult"},
    ("ExperimentVersion", "CONTAINS"): {"ExperimentGate"},
    ("ExperimentRun", "SUPPORTS"): {"KnowledgeAtom", "ExperimentDeclaration"},
    ("Experiment", "SUPPORTS"): {"KnowledgeAtom"},
    ("ExperimentRun", "CONTRADICTS"): {"KnowledgeAtom"},
    ("ExperimentResult", "SUPPORTS"): {"KnowledgeAtom"},
    ("ExperimentResult", "CONTRADICTS"): {"KnowledgeAtom", "ExperimentDeclaration"},
    ("ExperimentRun", "VERIFIES"): {"ExperimentDeclaration", "KnowledgeAtom"},
    ("ExperimentRun", "PARTIALLY_VERIFIES"): {"ExperimentDeclaration", "KnowledgeAtom"},
    ("ExperimentRun", "INVALIDATES"): {"ExperimentDeclaration", "KnowledgeAtom"},
    ("ExperimentVersion", "SUPERSEDES"): {"ExperimentVersion"},
    ("ExperimentResult", "SUPERSEDES"): {"ExperimentResult"},
    ("ReviewDecision", "REVIEWED_AS"): {"Experiment", "ExperimentResult"},
}


def node_id_for(node_type: str, ref: str) -> str:
    return f"node:{node_type}:{ref}"


class ExperimentEvidence:
    """Creates and queries experiment-domain evidence nodes and edges."""

    def __init__(self, handle: StorageHandle) -> None:
        self.handle = handle

    # ------------------------------------------------------------ nodes
    def upsert_node(
        self,
        node_id: str,
        node_type: str,
        *,
        ref_id: str,
        label: str = "",
        source_id: str | None = None,
        snapshot_id: str | None = None,
        meta: dict[str, Any] | None = None,
    ) -> None:
        with self.handle.session() as session:
            existing = session.execute(
                text("SELECT node_id FROM evidence_nodes WHERE node_id = :nid"),
                {"nid": node_id},
            ).fetchone()
            if existing is not None:
                return
            session.execute(
                text(
                    "INSERT INTO evidence_nodes"
                    " (node_id, node_type, ref_id, source_id, snapshot_id, label, meta, created_at)"
                    " VALUES (:nid, :ntype, :ref, :sid, :snap, :label, :meta, :created)"
                ),
                {
                    "nid": node_id,
                    "ntype": node_type,
                    "ref": ref_id,
                    "sid": source_id,
                    "snap": snapshot_id,
                    "label": label,
                    "meta": _dumps(meta or {}),
                    "created": _now(),
                },
            )

    def node_exists(self, node_id: str) -> bool:
        with self.handle.session() as session:
            row = session.execute(
                text("SELECT node_id FROM evidence_nodes WHERE node_id = :nid"),
                {"nid": node_id},
            ).fetchone()
            return row is not None

    def get_node(self, node_id: str) -> dict[str, Any] | None:
        with self.handle.session() as session:
            row = session.execute(
                text(
                    "SELECT node_id, node_type, ref_id, source_id, snapshot_id, label, meta"
                    " FROM evidence_nodes WHERE node_id = :nid"
                ),
                {"nid": node_id},
            ).fetchone()
            if row is None:
                return None
            return {
                "node_id": row[0],
                "node_type": row[1],
                "ref_id": row[2],
                "source_id": row[3],
                "snapshot_id": row[4],
                "label": row[5],
                "meta": json.loads(row[6]) if row[6] else {},
            }

    # ------------------------------------------------------------ edges
    def add_edge(
        self,
        *,
        edge_type: str,
        from_node_id: str,
        to_node_id: str,
        evidence: dict[str, Any] | None = None,
        creation_method: str = "experiment-registry",
        creator_version: str = EXPERIMENTS_VERSION,
        confidence: float = 1.0,
        review_status: str = "ACCEPTED",
    ) -> None:
        from_node = self.get_node(from_node_id)
        to_node = self.get_node(to_node_id)
        if from_node is None:
            raise ValueError(f"dangling edge: from node {from_node_id} does not exist")
        if to_node is None:
            raise ValueError(f"dangling edge: to node {to_node_id} does not exist")
        allowed = EXPERIMENT_EDGE_COMBOS.get((from_node["node_type"], edge_type))
        if allowed is None or to_node["node_type"] not in allowed:
            raise ValueError(
                f"illegal edge combination: {from_node['node_type']} "
                f"-{edge_type}-> {to_node['node_type']}"
            )
        with self.handle.session() as session:
            existing = session.execute(
                text(
                    "SELECT id FROM evidence_edges"
                    " WHERE from_node_id = :f AND to_node_id = :t AND edge_type = :e"
                ),
                {"f": from_node_id, "t": to_node_id, "e": edge_type},
            ).fetchone()
            if existing is not None:
                return
            session.execute(
                text(
                    "INSERT INTO evidence_edges"
                    " (id, edge_type, from_node_id, to_node_id, confidence, creation_method,"
                    "  creator_version, evidence, review_status, created_at)"
                    " VALUES (:id, :e, :f, :t, :c, :cm, :cv, :ev, :rs, :created)"
                ),
                {
                    "id": f"edge:{uuid.uuid4().hex}",
                    "e": edge_type,
                    "f": from_node_id,
                    "t": to_node_id,
                    "c": confidence,
                    "cm": creation_method,
                    "cv": creator_version,
                    "ev": _dumps(evidence or {}),
                    "rs": review_status,
                    "created": _now(),
                },
            )

    def neighbors(self, node_id: str) -> list[dict[str, Any]]:
        with self.handle.session() as session:
            rows = session.execute(
                text(
                    "SELECT edge_type, from_node_id, to_node_id FROM evidence_edges"
                    " WHERE from_node_id = :nid OR to_node_id = :nid"
                ),
                {"nid": node_id},
            ).fetchall()
            return [
                {
                    "edge_type": row[0],
                    "from_node_id": row[1],
                    "to_node_id": row[2],
                }
                for row in rows
            ]

    def validate(self) -> list[str]:
        issues: list[str] = []
        with self.handle.session() as session:
            rows = session.execute(
                text(
                    "SELECT e.edge_type, e.from_node_id, e.to_node_id,"
                    " f.node_type AS ft, t.node_type AS tt"
                    " FROM evidence_edges e"
                    " LEFT JOIN evidence_nodes f ON f.node_id = e.from_node_id"
                    " LEFT JOIN evidence_nodes t ON t.node_id = e.to_node_id"
                )
            ).fetchall()
        for edge_type, from_id, to_id, from_type, to_type in rows:
            if from_type is None:
                issues.append(f"dangling from_node {from_id}")
                continue
            if to_type is None:
                issues.append(f"dangling to_node {to_id}")
                continue
            allowed = EXPERIMENT_EDGE_COMBOS.get((from_type, edge_type))
            if allowed is None or to_type not in allowed:
                issues.append(f"illegal edge {from_type} -{edge_type}-> {to_type}")
        return issues

    # ------------------------------------------------- convenience: register
    def register_experiment(
        self,
        *,
        experiment_id: str,
        version: int,
        source_snapshot_id: str,
        source_id: str,
        title: str,
        chapter: str,
        declaration_block_ids: list[str],
        compile_run_id: str,
    ) -> None:
        exp_node = node_id_for("Experiment", experiment_id)
        self.upsert_node(
            exp_node,
            "Experiment",
            ref_id=experiment_id,
            label=title,
            source_id=source_id,
            snapshot_id=source_snapshot_id,
            meta={"chapter": chapter},
        )
        version_node = node_id_for("ExperimentVersion", f"{experiment_id}:v{version}")
        self.upsert_node(
            version_node,
            "ExperimentVersion",
            ref_id=f"{experiment_id}:v{version}",
            label=f"{title} v{version}",
            source_id=source_id,
            snapshot_id=source_snapshot_id,
        )
        self.add_edge(
            edge_type="CONTAINS",
            from_node_id=exp_node,
            to_node_id=version_node,
            evidence={"version": version},
        )
        self.add_edge(
            edge_type="VERSION_OF",
            from_node_id=version_node,
            to_node_id=exp_node,
            evidence={"version": version},
        )
        for block_id in declaration_block_ids:
            decl_node = node_id_for("ExperimentDeclaration", block_id)
            if not self.node_exists(decl_node):
                self.upsert_node(
                    decl_node,
                    "ExperimentDeclaration",
                    ref_id=block_id,
                    label=block_id,
                    source_id=source_id,
                    snapshot_id=source_snapshot_id,
                )
            self.add_edge(
                edge_type="DECLARED_BY",
                from_node_id=exp_node,
                to_node_id=decl_node,
                evidence={"block": block_id},
            )
            self.add_edge(
                edge_type="REGISTERED_FROM",
                from_node_id=version_node,
                to_node_id=decl_node,
                evidence={"block": block_id, "version": version},
            )
        # Link through the shared compile-run graph for full traceability.
        compile_node = node_id_for("CompileRun", compile_run_id)
        if self.node_exists(compile_node):
            for block_id in declaration_block_ids:
                block_node = node_id_for("SourceBlock", block_id)
                if self.node_exists(block_node):
                    self.add_edge(
                        edge_type="CONTAINS",
                        from_node_id=decl_node,
                        to_node_id=block_node,
                        evidence={"block": block_id},
                    )

    def register_gate(
        self,
        *,
        experiment_id: str,
        manifest_version: int,
        gate_id: str,
        description: str,
    ) -> str:
        gate_node = node_id_for(
            "ExperimentGate", f"{experiment_id}:v{manifest_version}:{gate_id}"
        )
        self.upsert_node(
            gate_node,
            "ExperimentGate",
            ref_id=f"{experiment_id}:v{manifest_version}:{gate_id}",
            label=description or gate_id,
            meta={"gate_id": gate_id, "manifest_version": manifest_version},
        )
        version_node = node_id_for("ExperimentVersion", f"{experiment_id}:v{manifest_version}")
        if self.node_exists(version_node):
            self.add_edge(
                edge_type="CONTAINS",
                from_node_id=version_node,
                to_node_id=gate_node,
                evidence={"gate": gate_id},
            )
        return gate_node

    def register_run(
        self,
        *,
        experiment_id: str,
        run_id: str,
        manifest_version: int,
        source_snapshot_id: str,
        source_id: str,
        environment_id: str | None = None,
    ) -> None:
        run_node = node_id_for("ExperimentRun", run_id)
        self.upsert_node(
            run_node,
            "ExperimentRun",
            ref_id=run_id,
            label=f"run {run_id}",
            source_id=source_id,
            snapshot_id=source_snapshot_id,
            meta={"manifest_version": manifest_version},
        )
        exp_node = node_id_for("Experiment", experiment_id)
        if self.node_exists(exp_node):
            self.add_edge(
                edge_type="EXECUTED_AS",
                from_node_id=run_node,
                to_node_id=exp_node,
                evidence={"run": run_id},
            )
            self.add_edge(
                edge_type="CONTAINS",
                from_node_id=exp_node,
                to_node_id=run_node,
                evidence={"run": run_id},
            )
        if environment_id:
            env_node = node_id_for("Environment", environment_id)
            if self.node_exists(env_node):
                self.add_edge(
                    edge_type="RUN_IN",
                    from_node_id=run_node,
                    to_node_id=env_node,
                    evidence={"environment": environment_id},
                )

    def register_environment(self, environment_id: str, fingerprint_hash: str) -> str:
        env_node = node_id_for("Environment", environment_id)
        self.upsert_node(
            env_node,
            "Environment",
            ref_id=environment_id,
            label=f"environment {environment_id}",
            meta={"fingerprint_hash": fingerprint_hash},
        )
        return env_node

    def register_result(
        self,
        *,
        result_id: str,
        run_id: str,
        experiment_id: str,
        status: str,
        gate_results: list[dict[str, Any]],
        artifacts: list[dict[str, Any]],
        environment_id: str | None = None,
        source_id: str | None = None,
        snapshot_id: str | None = None,
        supersedes_result_id: str | None = None,
    ) -> None:
        result_node = node_id_for("ExperimentResult", result_id)
        self.upsert_node(
            result_node,
            "ExperimentResult",
            ref_id=result_id,
            label=f"result {result_id} ({status})",
            source_id=source_id,
            snapshot_id=snapshot_id,
            meta={"status": status},
        )
        run_node = node_id_for("ExperimentRun", run_id)
        if self.node_exists(run_node):
            self.add_edge(
                edge_type="CONTAINS",
                from_node_id=run_node,
                to_node_id=result_node,
                evidence={"result": result_id},
            )
        for gate in gate_results:
            gate_node = node_id_for(
                "ExperimentGate",
                f"{experiment_id}:v{gate.get('manifest_version', 1)}:{gate['gate_id']}",
            )
            if not self.node_exists(gate_node):
                gate_node = self.register_gate(
                    experiment_id=experiment_id,
                    manifest_version=int(gate.get("manifest_version", 1)),
                    gate_id=gate["gate_id"],
                    description=str(gate.get("description", "")),
                )
            self.add_edge(
                edge_type="PASSED_GATE" if gate.get("passed") else "FAILED_GATE",
                from_node_id=result_node,
                to_node_id=gate_node,
                evidence={"gate": gate["gate_id"]},
            )
        for artifact in artifacts:
            artifact_node = node_id_for("EvidenceArtifact", artifact["artifact_id"])
            if not self.node_exists(artifact_node):
                self.upsert_node(
                    artifact_node,
                    "EvidenceArtifact",
                    ref_id=artifact["artifact_id"],
                    label=str(artifact.get("filename", artifact["artifact_id"])),
                    source_id=source_id,
                    snapshot_id=snapshot_id,
                    meta={
                        "sha256": artifact.get("sha256"),
                        "sensitive": bool(artifact.get("sensitive", False)),
                    },
                )
            if self.node_exists(run_node):
                self.add_edge(
                    edge_type="PRODUCED",
                    from_node_id=run_node,
                    to_node_id=artifact_node,
                    evidence={"artifact": artifact["artifact_id"]},
                )
            self.add_edge(
                edge_type="MEASURED_BY",
                from_node_id=result_node,
                to_node_id=artifact_node,
                evidence={"artifact": artifact["artifact_id"]},
            )
        if supersedes_result_id:
            old_node = node_id_for("ExperimentResult", supersedes_result_id)
            if self.node_exists(old_node):
                self.add_edge(
                    edge_type="SUPERSEDES",
                    from_node_id=result_node,
                    to_node_id=old_node,
                    evidence={"supersedes": supersedes_result_id},
                )

    def record_review_decision(
        self,
        *,
        decision_id: str,
        target_node_id: str,
        decision: str,
        reason: str,
    ) -> str:
        review_node = node_id_for("ReviewDecision", decision_id)
        self.upsert_node(
            review_node,
            "ReviewDecision",
            ref_id=decision_id,
            label=f"{decision}: {reason[:80]}",
            meta={"decision": decision},
        )
        self.add_edge(
            edge_type="REVIEWED_AS",
            from_node_id=review_node,
            to_node_id=target_node_id,
            evidence={"decision": decision, "reason": reason},
        )
        target = self.get_node(target_node_id)
        if target is not None and target["node_type"] == "ExperimentResult":
            self.add_edge(
                edge_type="EVALUATED_BY",
                from_node_id=target_node_id,
                to_node_id=review_node,
                evidence={"decision": decision, "reason": reason},
            )
        return review_node
