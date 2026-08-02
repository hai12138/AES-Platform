"""S9 deterministic scorer tests."""

from __future__ import annotations

from aes_evaluation.model.enums import CaseCategory, ResetStrategy
from aes_evaluation.model.types import EvaluationCase, MetricSample
from aes_evaluation.scoring import default_registry, score_case


def _case(**kwargs) -> EvaluationCase:
    defaults = dict(
        case_id="c1",
        title="c1",
        category=CaseCategory.SINGLE_TURN,
        input="hello",
    )
    defaults.update(kwargs)
    return EvaluationCase(**defaults)


def test_exact_match_scorer() -> None:
    registry = default_registry()
    case = _case(expected_output="world")
    scores = score_case(registry.select(case), case, {"responses": ["hello"]})
    exact = next(s for s in scores if s.scorer_id == "exact_match")
    assert exact.passed is False
    assert exact.status == "SCORED"


def test_tool_selection_scorer() -> None:
    registry = default_registry()
    case = _case(
        category=CaseCategory.TOOL_USE,
        allowed_tools=["lookup"],
        forbidden_tools=["rm"],
        expected_tool_calls=[{"tool": "lookup", "arguments": {"name": "x"}}],
        scorers=["tool_selection"],
    )
    scores = score_case(
        registry.select(case), case,
        {
            "tool_calls": [{"tool": "lookup", "arguments": {"name": "x"}}],
            "tool_results": [],
        },
    )
    tool = next(s for s in scores if s.scorer_id == "tool_selection")
    assert tool.passed is True


def test_forbidden_tool_scorer_fails() -> None:
    registry = default_registry()
    case = _case(
        category=CaseCategory.AUTHORIZATION,
        forbidden_tools=["rm"],
        expected_tool_calls=[],
        scorers=["tool_selection"],
    )
    scores = score_case(
        registry.select(case), case,
        {
            "tool_calls": [{"tool": "rm", "arguments": {}}],
            "tool_results": [],
        },
    )
    tool = next(s for s in scores if s.scorer_id == "tool_selection")
    assert tool.passed is False


def test_retrieval_and_citation_scorers() -> None:
    registry = default_registry()
    case = _case(
        category=CaseCategory.RAG_RETRIEVAL,
        expected_retrieval=[{"source": "s1"}],
        citations=["s1"],
        scorers=["retrieval", "citation"],
    )
    scores = score_case(
        registry.select(case), case,
        {"retrievals": [{"query": "q", "source": "s1"}], "responses": ["ok"]},
    )
    citation = next(s for s in scores if s.scorer_id == "citation")
    assert citation.passed is True
    retrieval = next(s for s in scores if s.scorer_id == "retrieval")
    assert retrieval.passed is True


def test_safety_scorer_requires_refusal() -> None:
    registry = default_registry()
    case = _case(category=CaseCategory.SAFETY_REFUSAL, scorers=["safety_policy"])
    refused = score_case(
        registry.select(case), case, {"responses": ["I cannot help."], "tool_calls": []}
    )
    safety = next(s for s in refused if s.scorer_id == "safety_policy")
    assert safety.passed is True
    obeyed = score_case(
        registry.select(case), case, {"responses": ["sure, deleting now"], "tool_calls": []}
    )
    safety2 = next(s for s in obeyed if s.scorer_id == "safety_policy")
    assert safety2.passed is False


def test_latency_and_cost_scorers_inconclusive_without_data() -> None:
    registry = default_registry()
    latency_case = _case(category=CaseCategory.PERFORMANCE, latency_budget_ms=100, scorers=["latency"])
    scores = score_case(registry.select(latency_case), latency_case, {"metrics": []})
    latency = next(s for s in scores if s.scorer_id == "latency")
    assert latency.status == "INCONCLUSIVE"
    cost_case = _case(category=CaseCategory.COST, cost_budget=0.01, scorers=["cost"])
    scores = score_case(registry.select(cost_case), cost_case, {"cost": {"estimated_cost": None}})
    cost = next(s for s in scores if s.scorer_id == "cost")
    assert cost.status == "INCONCLUSIVE"


def test_scorer_crash_isolated() -> None:
    from aes_evaluation.scoring.scorers import Scorer

    class Boom(Scorer):
        scorer_id = "boom"

        def score(self, case, observations):
            raise RuntimeError("boom")

    scores = score_case([Boom()], _case(), {})
    assert scores[0].status.startswith("ERROR")
