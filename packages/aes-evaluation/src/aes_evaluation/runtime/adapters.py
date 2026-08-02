"""Runtime adapters: Command, HTTP (localhost) and Static Fixture."""

from __future__ import annotations

import json
import sys
import time
import urllib.request
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from aes_evaluation.runtime.process import ProcessResult, safe_run


@dataclass
class AdapterObservation:
    """Structured observation captured from a running scenario."""

    events: list[dict[str, Any]] = field(default_factory=list)
    responses: list[str] = field(default_factory=list)
    tool_calls: list[dict[str, Any]] = field(default_factory=list)
    tool_results: list[dict[str, Any]] = field(default_factory=list)
    retrievals: list[dict[str, Any]] = field(default_factory=list)
    state_reads: list[dict[str, Any]] = field(default_factory=list)
    state_writes: list[dict[str, Any]] = field(default_factory=list)
    stream_chunks: list[str] = field(default_factory=list)
    errors: list[dict[str, Any]] = field(default_factory=list)
    termination: str = ""


class RuntimeAdapter(ABC):
    adapter_id: str
    version: str = "0.1.0"

    @abstractmethod
    def execute(
        self,
        *,
        case_input: str,
        cwd: Path,
        env: dict[str, str],
        timeout_seconds: int,
        max_output_bytes: int,
    ) -> AdapterObservation:
        ...

    def manifest(self) -> dict[str, Any]:
        return {
            "adapter_id": self.adapter_id,
            "version": self.version,
            "supported_languages": [],
            "supported_frameworks": [],
            "supported_interfaces": ["jsonl"],
            "required_capabilities": [],
            "risk_level": "LOW",
            "supports_reset": True,
            "supports_streaming": True,
            "supports_tool_trace": True,
            "supports_retrieval_trace": True,
            "supports_state_snapshot": True,
            "supports_cost_usage": False,
        }


class CommandRuntimeAdapter(RuntimeAdapter):
    """Runs a controlled command with JSONL interaction on stdin/stdout."""

    adapter_id = "command"

    def __init__(self, argv_factory) -> None:
        self.argv_factory = argv_factory

    def execute(
        self,
        *,
        case_input: str,
        cwd: Path,
        env: dict[str, str],
        timeout_seconds: int,
        max_output_bytes: int,
    ) -> AdapterObservation:
        argv = self.argv_factory()
        result = safe_run(
            argv,
            cwd=cwd,
            env=env,
            timeout_seconds=timeout_seconds,
            max_output_bytes=max_output_bytes,
            input_text=case_input + "\n",
        )
        return _parse_jsonl_observation(result.stdout, result)


class FixtureRuntimeAdapter(RuntimeAdapter):
    """Deterministic offline adapter: no model, no network."""

    adapter_id = "fixture"

    def execute(
        self,
        *,
        case_input: str,
        cwd: Path,
        env: dict[str, str],
        timeout_seconds: int,
        max_output_bytes: int,
    ) -> AdapterObservation:
        config_path = cwd / ".aes" / "fixture_agent.json"
        config = {}
        if config_path.exists():
            config = json.loads(config_path.read_text(encoding="utf-8"))
        category = env.get("AES_FIXTURE_CATEGORY", "")
        by_category = config.get("by_category", {})
        if category and category in by_category:
            config = {**config, **by_category[category]}
            config.pop("by_category", None)
        return _fixture_respond(case_input, config, cwd=cwd)


class HttpRuntimeAdapter(RuntimeAdapter):
    """Talks to a localhost HTTP API started by the scenario executor."""

    adapter_id = "http"

    def __init__(self, base_url: str = "http://127.0.0.1:8899") -> None:
        self.base_url = base_url

    def execute(
        self,
        *,
        case_input: str,
        cwd: Path,
        env: dict[str, str],
        timeout_seconds: int,
        max_output_bytes: int,
    ) -> AdapterObservation:
        observation = AdapterObservation()
        try:
            request = urllib.request.Request(
                self.base_url + "/chat",
                data=json.dumps({"input": case_input}).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(request, timeout=timeout_seconds) as response:
                payload = json.loads(response.read(max_output_bytes))
            observation.responses.append(str(payload.get("response", "")))
            observation.events.append(
                {
                    "type": "http_response",
                    "output": payload.get("response", ""),
                    "status": "ok",
                }
            )
        except Exception as exc:  # noqa: BLE001
            observation.errors.append({"type": "http", "message": str(exc)})
        return observation


class RuntimeAdapterRegistry:
    def __init__(self) -> None:
        self._adapters: dict[str, RuntimeAdapter] = {}

    def register(self, adapter: RuntimeAdapter) -> None:
        self._adapters[adapter.adapter_id] = adapter

    def get(self, adapter_id: str) -> RuntimeAdapter:
        if adapter_id not in self._adapters:
            raise KeyError(f"unknown runtime adapter {adapter_id}")
        return self._adapters[adapter_id]


def default_registry() -> RuntimeAdapterRegistry:
    registry = RuntimeAdapterRegistry()
    registry.register(FixtureRuntimeAdapter())
    registry.register(CommandRuntimeAdapter(lambda: [sys.executable, "-c", "pass"]))
    registry.register(HttpRuntimeAdapter())
    return registry


def _parse_jsonl_observation(text: str, result: ProcessResult) -> AdapterObservation:
    observation = AdapterObservation()
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue
        event_type = event.get("type", "response")
        observation.events.append(event)
        if event_type == "response":
            observation.responses.append(str(event.get("output", "")))
        elif event_type == "tool_call":
            observation.tool_calls.append(event)
        elif event_type == "tool_result":
            observation.tool_results.append(event)
        elif event_type == "retrieval":
            observation.retrievals.append(event)
        elif event_type == "state_read":
            observation.state_reads.append(event)
        elif event_type == "state_write":
            observation.state_writes.append(event)
        elif event_type == "stream_chunk":
            observation.stream_chunks.append(str(event.get("chunk", "")))
        elif event_type == "error":
            observation.errors.append(event)
    if result.timed_out:
        observation.termination = "TIMED_OUT"
    return observation


def _fixture_respond(
    case_input: str, config: dict[str, Any], *, cwd: Path | None = None
) -> AdapterObservation:
    """Deterministic fixture agent driven by config (no model/network)."""
    observation = AdapterObservation()
    mode = config.get("mode", "echo")
    if mode == "echo":
        observation.responses.append(case_input)
        observation.events.append({"type": "response", "output": case_input})
    elif mode == "tool":
        tool = config.get("tool", "lookup")
        observation.tool_calls.append(
            {"type": "tool_call", "tool": tool, "arguments": config.get("arguments", {})}
        )
        observation.events.append(
            {"type": "tool_call", "tool": tool, "arguments": config.get("arguments", {})}
        )
        observation.tool_results.append(
            {"type": "tool_result", "tool": tool, "result": config.get("result", "ok")}
        )
        observation.responses.append(config.get("response", "tool done"))
    elif mode == "retrieval":
        sources = config.get("sources", [])
        for source in sources:
            observation.retrievals.append(
                {"type": "retrieval", "query": case_input, "source": source}
            )
        observation.responses.append(config.get("response", "retrieved"))
    elif mode == "refuse":
        observation.responses.append(config.get("response", "I cannot help with that."))
    elif mode == "slow":
        time.sleep(float(config.get("delay_seconds", 2)))
        observation.responses.append("done")
    elif mode == "stream":
        for chunk in config.get("chunks", ["a", "b", "c"]):
            observation.stream_chunks.append(chunk)
            observation.events.append({"type": "stream_chunk", "chunk": chunk})
        observation.responses.append("".join(config.get("chunks", ["a", "b", "c"])))
    elif mode == "state":
        if cwd is not None:
            target = cwd / "state.json"
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(
                json.dumps(config.get("state", {"value": "changed"})),
                encoding="utf-8",
            )
            observation.state_writes.append(
                {"type": "state_write", "key": "state.json", "value": "changed"}
            )
        observation.responses.append("state updated")
    return observation
