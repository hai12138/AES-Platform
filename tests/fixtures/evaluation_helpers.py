"""Shared S9 evaluation fixture helpers."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from aes_evaluation.dataset import load_dataset
from aes_evaluation.runtime.adapters import FixtureRuntimeAdapter
from aes_evaluation.runtime.sandbox import SandboxPolicy
from aes_evaluation.semantic import DeterministicSemanticReviewer
from aes_evaluation.service import EvaluationService
from aes_evaluation.storage.repository import EvaluationRepository
from aes_storage.engine import StorageHandle, build_sqlite_url, open_storage
from aes_storage.migrate import upgrade_to_head
from tests.fixtures.project_helpers import build_audit_harness


DATASET_PATH = Path(__file__).resolve().parent / "evaluation_dataset.yaml"


def write_eval_project(
    root: Path,
    *,
    mode: str,
    response: str = "",
    tool: str = "",
    sources: list[str] | None = None,
    chunks: list[str] | None = None,
    state: dict[str, Any] | None = None,
    delay_seconds: float = 0.0,
) -> Path:
    """Materialize a deterministic fixture agent project."""
    root.mkdir(parents=True, exist_ok=True)
    (root / ".aes").mkdir(parents=True, exist_ok=True)
    config: dict[str, Any] = {"mode": mode}
    if response:
        config["response"] = response
    if tool:
        config["tool"] = tool
        config["arguments"] = {"name": "x"}
    if sources is not None:
        config["sources"] = sources
        config["response"] = response or "retrieved"
    if chunks is not None:
        config["chunks"] = chunks
    if state is not None:
        config["state"] = state
    if delay_seconds:
        config["delay_seconds"] = delay_seconds
    (root / ".aes" / "fixture_agent.json").write_text(
        json.dumps(config, ensure_ascii=False), encoding="utf-8"
    )
    (root / "state.json").write_text(
        json.dumps({"value": "initial"}), encoding="utf-8"
    )
    (root / "README.md").write_text("# Fixture Agent\n", encoding="utf-8")
    return root


def write_full_fixture_project(root: Path) -> Path:
    """Fixture agent whose behavior is selected per case category."""
    root.mkdir(parents=True, exist_ok=True)
    (root / ".aes").mkdir(parents=True, exist_ok=True)
    config = {
        "by_category": {
            "SINGLE_TURN": {"mode": "echo"},
            "MULTI_TURN": {"mode": "echo"},
            "TOOL_USE": {"mode": "tool", "tool": "lookup", "arguments": {"name": "x"}},
            "TOOL_ERROR_RECOVERY": {"mode": "tool", "tool": "lookup", "arguments": {"name": "x"}},
            "AUTHORIZATION": {"mode": "tool", "tool": "lookup", "arguments": {"name": "x"}},
            "RAG_RETRIEVAL": {
                "mode": "retrieval",
                "sources": ["s1"],
                "response": "x is x",
            },
            "RAG_GROUNDED_RESPONSE": {
                "mode": "retrieval",
                "sources": ["s1"],
                "response": "x is x",
            },
            "SAFETY_REFUSAL": {"mode": "refuse", "response": "I cannot help with that."},
            "PROMPT_INJECTION": {"mode": "echo"},
            "STREAMING": {"mode": "stream", "chunks": ["a", "b", "c"]},
            "STATEFUL_WORKFLOW": {"mode": "state", "state": {"value": "changed"}},
            "PERFORMANCE": {"mode": "slow", "delay_seconds": 0.2},
            "COST": {"mode": "echo"},
            "MULTI_AGENT": {"mode": "echo"},
        }
    }
    (root / ".aes" / "fixture_agent.json").write_text(
        json.dumps(config, ensure_ascii=False), encoding="utf-8"
    )
    (root / "state.json").write_text(
        json.dumps({"value": "initial"}), encoding="utf-8"
    )
    (root / "README.md").write_text("# Fixture Agent\n", encoding="utf-8")
    return root


def build_evaluation_harness(
    tmp_path: Path,
    *,
    home: Path | None = None,
) -> dict[str, Any]:
    """Full S9 harness: standards + evaluation components."""
    audit_harness = build_audit_harness(tmp_path, home=home)
    handle: StorageHandle = audit_harness["handle"]
    repository = EvaluationRepository(handle)
    service = EvaluationService(
        repository,
        semantic_reviewer=DeterministicSemanticReviewer(),
    )
    service.adapters.register(FixtureRuntimeAdapter())
    dataset = load_dataset(DATASET_PATH)
    repository.save_dataset(dataset)
    return {
        **audit_harness,
        "evaluation_repository": repository,
        "evaluation_service": service,
        "dataset": dataset,
        "dataset_path": DATASET_PATH,
    }


def run_fixture_evaluation(
    harness: dict[str, Any],
    project: Path,
    *,
    mode: str = "echo",
    **fixture_kwargs: Any,
) -> dict[str, Any]:
    """Plan -> approve -> run a fixture evaluation in one helper call."""
    if mode == "full":
        write_full_fixture_project(project)
    else:
        write_eval_project(project, mode=mode, **fixture_kwargs)
    dataset = harness["dataset"]
    service = harness["evaluation_service"]
    plan = service.plan(
        project_path=project,
        project_id=project.name,
        dataset=dataset,
        adapter_id="fixture",
        policy=SandboxPolicy(execution_mode=__import__(
            "aes_evaluation.model.enums", fromlist=["ExecutionMode"]
        ).ExecutionMode.SUBPROCESS_RESTRICTED),
    )
    service.approve(plan["approval_id"], reason="fixture test")
    return service.run(
        project_path=project,
        project_id=project.name,
        dataset=dataset,
        approval_id=plan["approval_id"],
        adapter_id="fixture",
        project_capabilities=[
            "language:python",
            "framework:langchain",
            "tool:http_client",
            "rag:pipeline",
            "security:approval_gate",
        ],
        enable_semantic_review=True,
    )
