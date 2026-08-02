"""Integration tests: experiment evidence graph nodes, edges and traces."""

from __future__ import annotations

import sys

from aes_experiments.evidence import node_id_for
from tests.fixtures.experiment_helpers import (
    build_experiment_harness,
    register_first_candidate,
    threshold_gate,
)


def test_experiment_evidence_nodes_and_edges(tmp_path) -> None:  # noqa: ANN001
    harness = build_experiment_harness(tmp_path)
    registered = register_first_candidate(
        harness,
        run_steps=[[sys.executable, "chapter4/experiments/e1/run_ok.py"]],
        fixtures=["chapter4/experiments/e1/run_ok.py"],
        gates=[threshold_gate("gate-1", "recovery_rate", 0.8)],
    )
    evidence = harness["service"].evidence
    experiment_id = registered["experiment_id"]
    assert evidence.node_exists(node_id_for("Experiment", experiment_id))
    assert evidence.node_exists(node_id_for("ExperimentVersion", f"{experiment_id}:v1"))
    assert evidence.node_exists(node_id_for("ExperimentGate", f"{experiment_id}:v1:gate-1"))

    run = harness["service"].run(experiment_id)
    assert evidence.node_exists(node_id_for("ExperimentRun", run["run_id"]))
    result = harness["service"].result(run["run_id"])
    assert evidence.node_exists(node_id_for("ExperimentResult", result["result_id"]))
    assert evidence.node_exists(node_id_for("Environment", f"ENV-{result['environment']['fingerprint_hash'][:12]}"))

    issues = evidence.validate()
    assert issues == []


def test_experiment_trace_to_declaration_and_snapshot(tmp_path) -> None:  # noqa: ANN001
    harness = build_experiment_harness(tmp_path)
    registered = register_first_candidate(
        harness,
        run_steps=[[sys.executable, "chapter4/experiments/e1/run_ok.py"]],
        fixtures=["chapter4/experiments/e1/run_ok.py"],
        gates=[threshold_gate("gate-1", "recovery_rate", 0.8)],
    )
    evidence = harness["service"].evidence
    experiment_id = registered["experiment_id"]
    exp_node = node_id_for("Experiment", experiment_id)
    neighbors = evidence.neighbors(exp_node)
    edge_types = {neighbor["edge_type"] for neighbor in neighbors}
    assert "DECLARED_BY" in edge_types
    assert "CONTAINS" in edge_types

    # Registration records declaration block ids; look them up from the repo.
    sources = harness["experiment_repository"].sources_for_experiment(experiment_id)
    assert sources
    declaration_node = node_id_for("ExperimentDeclaration", sources[0]["source_block_id"])
    assert evidence.node_exists(declaration_node)


def test_result_gate_edges_registered(tmp_path) -> None:  # noqa: ANN001
    harness = build_experiment_harness(tmp_path)
    registered = register_first_candidate(
        harness,
        run_steps=[[sys.executable, "chapter4/experiments/e1/run_ok.py"]],
        fixtures=["chapter4/experiments/e1/run_ok.py"],
        gates=[threshold_gate("gate-1", "recovery_rate", 0.8)],
    )
    run = harness["service"].run(registered["experiment_id"])
    result = harness["service"].result(run["run_id"])
    evidence = harness["service"].evidence
    result_node = node_id_for("ExperimentResult", result["result_id"])
    neighbors = evidence.neighbors(result_node)
    edge_types = {neighbor["edge_type"] for neighbor in neighbors}
    assert "PASSED_GATE" in edge_types
    assert "MEASURED_BY" in edge_types
    assert "CONTAINS" in edge_types
    issues = evidence.validate()
    assert issues == []


def test_review_decision_edge(tmp_path) -> None:  # noqa: ANN001
    harness = build_experiment_harness(tmp_path)
    registered = register_first_candidate(
        harness,
        run_steps=[[sys.executable, "chapter4/experiments/e1/run_ok.py"]],
        fixtures=["chapter4/experiments/e1/run_ok.py"],
        gates=[threshold_gate("gate-1", "recovery_rate", 0.8)],
    )
    run = harness["service"].run(registered["experiment_id"])
    result = harness["service"].result(run["run_id"])
    harness["service"].review_result(result["result_id"], reason="verified", decision="ACCEPT")
    evidence = harness["service"].evidence
    result_node = node_id_for("ExperimentResult", result["result_id"])
    neighbors = evidence.neighbors(result_node)
    edge_types = {neighbor["edge_type"] for neighbor in neighbors}
    assert "EVALUATED_BY" in edge_types
    issues = evidence.validate()
    assert issues == []
