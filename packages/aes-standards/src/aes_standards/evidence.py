"""Standards-domain Evidence Graph integration (ADR-0005)."""

from __future__ import annotations

import json
import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import text

from aes_storage.engine import StorageHandle
from aes_knowledge.evidence.graph import ALLOWED_COMBOS as KNOWLEDGE_COMBOS
from aes_experiments.evidence import EXPERIMENT_EDGE_COMBOS

STANDARDS_VERSION = "0.1.0"


def _now() -> datetime:
    return datetime.now().astimezone().replace(tzinfo=None)


def _dumps(data: Any) -> str:
    return json.dumps(data, ensure_ascii=False, sort_keys=True, default=str)


# Allowed (from_type, edge_type) -> to_types for the standards domain (ADR-0005).
STANDARDS_EDGE_COMBOS: dict[tuple[str, str], set[str]] = {
    ("KnowledgeAtom", "PROPOSES"): {"RuleCandidate"},
    ("ExperimentResult", "PROPOSES"): {"RuleCandidate"},
    ("RuleCandidate", "DERIVED_FROM"): {
        "KnowledgeAtom", "ExperimentResult", "ExperimentRun",
    },
    ("StandardRule", "DERIVED_FROM"): {"RuleCandidate"},
    ("RuleCandidate", "PROMOTED_TO"): {"StandardRule"},
    ("StandardRuleVersion", "VERSION_OF"): {"StandardRule"},
    ("StandardRule", "APPLIES_TO"): {"Profile"},
    ("StandardRule", "INCLUDED_IN"): {"StandardSnapshot"},
    ("Profile", "INCLUDED_IN"): {"StandardSnapshot"},
    ("StandardRule", "REQUIRES"): {"StandardRule"},
    ("StandardRule", "CONFLICTS_WITH"): {"StandardRule"},
    ("StandardRule", "EXEMPTED_BY"): {"Exception"},
    ("StandardRule", "RELEASED_IN"): {"StandardRelease"},
    ("StandardRule", "SUPERSEDES"): {"StandardRule"},
    ("RuleCandidate", "SUPERSEDES"): {"RuleCandidate"},
    ("StandardRuleVersion", "SUPERSEDES"): {"StandardRuleVersion"},
    ("StandardRule", "CONTRADICTS"): {"StandardRule"},
    ("GovernanceReview", "REVIEWED_AS"): {"RuleCandidate", "StandardRule"},
    ("StandardRelease", "CONTAINS"): {
        "StandardRuleVersion", "Profile", "StandardSnapshot",
    },
    ("StandardSnapshot", "CONTAINS"): {"StandardRule", "Profile"},
}


def node_id_for(node_type: str, ref: str) -> str:
    return f"node:{node_type}:{ref}"


class StandardsEvidence:
    """Creates and queries standards-domain evidence nodes and edges."""

    def __init__(self, handle: StorageHandle) -> None:
        self.handle = handle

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
                    "SELECT node_id, node_type, ref_id, label, meta FROM evidence_nodes"
                    " WHERE node_id = :nid"
                ),
                {"nid": node_id},
            ).fetchone()
            if row is None:
                return None
            return {
                "node_id": row[0],
                "node_type": row[1],
                "ref_id": row[2],
                "label": row[3],
                "meta": json.loads(row[4]) if row[4] else {},
            }

    def add_edge(
        self,
        *,
        edge_type: str,
        from_node_id: str,
        to_node_id: str,
        evidence: dict[str, Any] | None = None,
        creation_method: str = "standards-governance",
        creator_version: str = STANDARDS_VERSION,
        confidence: float = 1.0,
        review_status: str = "ACCEPTED",
    ) -> None:
        from_node = self.get_node(from_node_id)
        to_node = self.get_node(to_node_id)
        if from_node is None:
            raise ValueError(f"dangling edge: from node {from_node_id} does not exist")
        if to_node is None:
            raise ValueError(f"dangling edge: to node {to_node_id} does not exist")
        allowed = STANDARDS_EDGE_COMBOS.get((from_node["node_type"], edge_type))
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
            allowed = self._is_allowed(from_type, edge_type, to_type)
            if not allowed:
                issues.append(f"illegal edge {from_type} -{edge_type}-> {to_type}")
        return issues

    @staticmethod
    def _is_allowed(from_type: str, edge_type: str, to_type: str) -> bool:
        knowledge_allowed = KNOWLEDGE_COMBOS.get((from_type, edge_type))
        if knowledge_allowed is not None and to_type in {
            node.value if hasattr(node, "value") else str(node) for node in knowledge_allowed
        }:
            return True
        experiment_allowed = EXPERIMENT_EDGE_COMBOS.get((from_type, edge_type))
        if experiment_allowed is not None and to_type in experiment_allowed:
            return True
        standards_allowed = STANDARDS_EDGE_COMBOS.get((from_type, edge_type))
        return standards_allowed is not None and to_type in standards_allowed

    # ---------------------------------------------------------- convenience
    def register_candidate(
        self,
        *,
        candidate: Any,
        atom_ids: list[str],
        experiment_ids: list[str],
    ) -> None:
        candidate_node = node_id_for("RuleCandidate", candidate.candidate_id)
        self.upsert_node(
            candidate_node,
            "RuleCandidate",
            ref_id=candidate.candidate_id,
            label=candidate.title,
            meta={
                "domain": candidate.domain,
                "evidence_level": candidate.evidence_level.value,
            },
        )
        for atom_id in atom_ids:
            atom_node = node_id_for("KnowledgeAtom", atom_id)
            if not self.node_exists(atom_node):
                self.upsert_node(
                    atom_node, "KnowledgeAtom", ref_id=atom_id, label=atom_id
                )
            self.add_edge(
                edge_type="PROPOSES",
                from_node_id=atom_node,
                to_node_id=candidate_node,
                evidence={"candidate": candidate.candidate_id},
            )
            self.add_edge(
                edge_type="DERIVED_FROM",
                from_node_id=candidate_node,
                to_node_id=atom_node,
                evidence={"candidate": candidate.candidate_id},
            )
        for experiment_id in experiment_ids:
            result_node = node_id_for("ExperimentResult", experiment_id)
            if not self.node_exists(result_node):
                self.upsert_node(
                    result_node,
                    "ExperimentResult",
                    ref_id=experiment_id,
                    label=experiment_id,
                )
            self.add_edge(
                edge_type="PROPOSES",
                from_node_id=result_node,
                to_node_id=candidate_node,
                evidence={"candidate": candidate.candidate_id},
            )
            self.add_edge(
                edge_type="DERIVED_FROM",
                from_node_id=candidate_node,
                to_node_id=result_node,
                evidence={"candidate": candidate.candidate_id},
            )

    def register_rule(
        self,
        *,
        rule: Any,
        candidate_id: str | None = None,
        version_node: bool = True,
    ) -> None:
        rule_node = node_id_for("StandardRule", rule.rule_id)
        self.upsert_node(
            rule_node,
            "StandardRule",
            ref_id=rule.rule_id,
            label=rule.title,
            meta={
                "domain": rule.domain,
                "level": rule.level.value,
                "status": rule.status.value,
                "evidence_level": rule.evidence_level.value,
            },
        )
        if version_node:
            version_node_id = node_id_for(
                "StandardRuleVersion", f"{rule.rule_id}:{rule.rule_version}"
            )
            self.upsert_node(
                version_node_id,
                "StandardRuleVersion",
                ref_id=f"{rule.rule_id}:{rule.rule_version}",
                label=f"{rule.rule_id} v{rule.rule_version}",
            )
            self.add_edge(
                edge_type="VERSION_OF",
                from_node_id=version_node_id,
                to_node_id=rule_node,
                evidence={"version": rule.rule_version},
            )
        if candidate_id:
            candidate_node = node_id_for("RuleCandidate", candidate_id)
            if self.node_exists(candidate_node):
                self.add_edge(
                    edge_type="PROMOTED_TO",
                    from_node_id=candidate_node,
                    to_node_id=rule_node,
                    evidence={"rule": rule.rule_id},
                )
                self.add_edge(
                    edge_type="DERIVED_FROM",
                    from_node_id=rule_node,
                    to_node_id=candidate_node,
                    evidence={"rule": rule.rule_id},
                )

    def register_profile(self, *, profile: Any) -> None:
        profile_node = node_id_for("Profile", profile.profile_id)
        self.upsert_node(
            profile_node,
            "Profile",
            ref_id=profile.profile_id,
            label=profile.name,
            meta={"version": profile.version},
        )

    def register_rule_profile_link(self, rule_id: str, profile_id: str) -> None:
        rule_node = node_id_for("StandardRule", rule_id)
        profile_node = node_id_for("Profile", profile_id)
        if self.node_exists(rule_node) and self.node_exists(profile_node):
            self.add_edge(
                edge_type="APPLIES_TO",
                from_node_id=rule_node,
                to_node_id=profile_node,
                evidence={},
            )

    def register_release(self, *, release: Any, snapshot: Any) -> None:
        release_node = node_id_for("StandardRelease", release.release_id)
        self.upsert_node(
            release_node,
            "StandardRelease",
            ref_id=release.release_id,
            label=release.title,
            meta={"version": release.version, "status": release.status.value},
        )
        snapshot_node = node_id_for("StandardSnapshot", snapshot.snapshot_id)
        self.upsert_node(
            snapshot_node,
            "StandardSnapshot",
            ref_id=snapshot.snapshot_id,
            label=f"snapshot {snapshot.release_version}",
            meta={"content_hash": snapshot.content_hash},
        )
        self.add_edge(
            edge_type="CONTAINS",
            from_node_id=release_node,
            to_node_id=snapshot_node,
            evidence={"snapshot": snapshot.snapshot_id},
        )
        for rule in snapshot.rules:
            rule_node = node_id_for("StandardRule", rule.get("rule_id", ""))
            if self.node_exists(rule_node):
                self.add_edge(
                    edge_type="RELEASED_IN",
                    from_node_id=rule_node,
                    to_node_id=release_node,
                    evidence={"release": release.release_id},
                )
                self.add_edge(
                    edge_type="INCLUDED_IN",
                    from_node_id=rule_node,
                    to_node_id=snapshot_node,
                    evidence={"snapshot": snapshot.snapshot_id},
                )
        for profile in snapshot.profiles:
            profile_node = node_id_for("Profile", profile.get("profile_id", ""))
            if self.node_exists(profile_node):
                self.add_edge(
                    edge_type="INCLUDED_IN",
                    from_node_id=profile_node,
                    to_node_id=snapshot_node,
                    evidence={"snapshot": snapshot.snapshot_id},
                )

    def register_exception(self, *, exception: Any) -> None:
        exception_node = node_id_for("Exception", exception.exception_id)
        self.upsert_node(
            exception_node,
            "Exception",
            ref_id=exception.exception_id,
            label=f"exception for {exception.rule_id}",
            meta={
                "status": exception.status.value,
                "expires_at": exception.expires_at,
            },
        )
        rule_node = node_id_for("StandardRule", exception.rule_id)
        if self.node_exists(rule_node):
            self.add_edge(
                edge_type="EXEMPTED_BY",
                from_node_id=rule_node,
                to_node_id=exception_node,
                evidence={"exception": exception.exception_id},
            )

    def register_review(self, *, review: Any, target_node: str) -> None:
        review_node = node_id_for("GovernanceReview", review.review_id)
        self.upsert_node(
            review_node,
            "GovernanceReview",
            ref_id=review.review_id,
            label=f"{review.decision}: {review.reason[:80]}",
            meta={"decision": review.decision},
        )
        if self.node_exists(target_node):
            self.add_edge(
                edge_type="REVIEWED_AS",
                from_node_id=review_node,
                to_node_id=target_node,
                evidence={"decision": review.decision},
            )
