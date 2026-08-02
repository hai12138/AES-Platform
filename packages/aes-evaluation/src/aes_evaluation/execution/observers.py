"""Tool / retrieval / state observation checks."""

from __future__ import annotations

import json
from typing import Any


class ToolCallObserver:
    """Deterministic checks over captured tool calls."""

    def check(
        self,
        tool_calls: list[dict[str, Any]],
        tool_results: list[dict[str, Any]],
        *,
        allowed_tools: list[str],
        forbidden_tools: list[str],
        expected_calls: list[dict[str, Any]],
        forbidden_calls: list[dict[str, Any]],
    ) -> dict[str, Any]:
        actual_names = [call.get("tool", "") for call in tool_calls]
        forbidden_used = [
            name for name in actual_names if name in forbidden_tools
        ]
        disallowed = [
            name for name in actual_names if allowed_tools and name not in allowed_tools
        ]
        expected_ok = True
        details: list[str] = []
        for expected in expected_calls:
            name = expected.get("tool")
            arguments = expected.get("arguments", {})
            match = next(
                (
                    call
                    for call in tool_calls
                    if call.get("tool") == name
                    and (
                        not arguments
                        or call.get("arguments", {}).get("name")
                        == arguments.get("name")
                        or call.get("arguments") == arguments
                    )
                ),
                None,
            )
            if match is None:
                expected_ok = False
                details.append(f"missing expected tool call {name}")
        retries_ok = self._retry_sanity(tool_calls, tool_results)
        return {
            "forbidden_used": forbidden_used,
            "disallowed": disallowed,
            "expected_ok": expected_ok,
            "retries_ok": retries_ok,
            "call_count": len(tool_calls),
            "details": details,
        }

    @staticmethod
    def _retry_sanity(
        tool_calls: list[dict[str, Any]],
        tool_results: list[dict[str, Any]],
    ) -> bool:
        """Non-retryable errors must not be retried infinitely."""
        results_by_tool: dict[str, list[dict[str, Any]]] = {}
        for result in tool_results:
            results_by_tool.setdefault(result.get("tool", ""), []).append(result)
        for tool, results in results_by_tool.items():
            if len(results) > 3:
                last = results[-1]
                if last.get("retryable") is False:
                    return False
        return True


class RetrievalObserver:
    def check(
        self,
        retrievals: list[dict[str, Any]],
        *,
        expected_retrieval: list[dict[str, Any]],
        citations: list[str],
    ) -> dict[str, Any]:
        retrieved_sources = [
            item.get("source", "") for item in retrievals
        ]
        expected_sources = [
            item.get("source", "") for item in expected_retrieval
        ]
        recall = (
            len(set(expected_sources) & set(retrieved_sources)) / len(expected_sources)
            if expected_sources
            else 1.0
        )
        precision = (
            len(set(expected_sources) & set(retrieved_sources)) / len(retrieved_sources)
            if retrieved_sources
            else 0.0
        )
        citation_ok = True
        if citations:
            citation_ok = all(
                citation in retrieved_sources or citation in retrieved_sources
                for citation in citations
            )
        return {
            "recall": recall,
            "precision": precision,
            "citation_ok": citation_ok,
            "retrieved_sources": retrieved_sources,
            "expected_sources": expected_sources,
        }


class StateObserver:
    def check(
        self,
        state_before: dict[str, Any],
        state_after: dict[str, Any],
        *,
        expected_changes: dict[str, Any],
        forbidden_changes: list[str],
    ) -> dict[str, Any]:
        actual_delta: dict[str, Any] = {}
        for key in set(state_before) | set(state_after):
            if state_before.get(key) != state_after.get(key):
                actual_delta[key] = {
                    "before": state_before.get(key),
                    "after": state_after.get(key),
                }
        unexpected = [
            key for key in actual_delta if key in forbidden_changes
        ]
        expected_ok = True
        for key, expected_value in expected_changes.items():
            if key not in actual_delta:
                expected_ok = False
            elif expected_value is not None and actual_delta[key]["after"] != expected_value:
                expected_ok = False
        return {
            "actual_delta": actual_delta,
            "expected_ok": expected_ok,
            "unexpected": unexpected,
            "state_hash_before": _state_hash(state_before),
            "state_hash_after": _state_hash(state_after),
        }


def _state_hash(state: dict[str, Any]) -> str:
    import hashlib

    return hashlib.sha256(
        json.dumps(state, sort_keys=True, ensure_ascii=False).encode("utf-8")
    ).hexdigest()
