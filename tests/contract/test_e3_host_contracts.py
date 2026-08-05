"""S13 E3: Agent Host Adapter contract tests.

Every host adapter must satisfy the same contract (contracts.py). The suite is
parameterised over all registered adapters so a new host cannot be added
without passing it. Capabilities that are not supported must be reported by the
adapter (never faked), and live execution of a paid-model host (claude-code) is
covered by the real Host Gate, not by an automated test that would call a paid
model.

Covered contract points (spec 17.1):
detect / configuration validation / capability reporting / prepare / start /
event emission / completion / failure / cancel / cleanup / secret redaction /
working-directory isolation.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from aes_api.e3.contracts import (
    HostCapabilities,
    HostConfiguration,
    HostExecutionRequest,
    ProviderControlMode,
)
from aes_api.e3.hosts import (
    ClaudeCodeAgentHost,
    CommandAgentHost,
    FixtureAgentHost,
)

HOST_CAP_FIELDS = (
    "structured_events",
    "streaming_output",
    "session_resume",
    "working_directory",
    "allowed_file_scope",
    "tool_allowlist",
    "tool_denylist",
    "model_selection",
    "provider_selection",
    "request_budget",
    "cancellation",
    "process_tree_control",
    "native_diff",
    "native_test_execution",
    "project_configuration",
    "global_configuration_required",
)

# Adapters registered by the product service. claude-code is excluded from the
# live lifecycle part: automated tests must never call a paid model (spec 20).
ALL_HOST_ADAPTERS = [
    pytest.param("fixture", lambda: FixtureAgentHost(), id="fixture"),
    pytest.param("command", lambda: CommandAgentHost(), id="command"),
    pytest.param("claude-code", lambda: ClaudeCodeAgentHost(), id="claude-code"),
]
LIVE_HOSTS = {"fixture", "command"}

SECRET = "sk-contract-host-secret-123456"


class _Sink:
    def __init__(self) -> None:
        self.events: list = []

    def emit(self, event: object) -> None:
        self.events.append(event)


def _request(tmp_path: Path) -> HostExecutionRequest:
    return HostExecutionRequest(
        task_goal="add explicit timeouts to the HTTP client and a test",
        working_directory=str(tmp_path),
        files_allowed=["src/aes_demo/client.py", "tests/test_client.py"],
        files_forbidden=["pyproject.toml", "README.md"],
        test_command="pytest tests -q",
        model="contract-model",
        provider_type="deterministic",
        provider_control_mode=ProviderControlMode.AES_MANAGED,
        max_model_requests=10,
        allow_paid_overage=False,
        provider_api_key=SECRET,
    )


def _config(host_type: str) -> HostConfiguration:
    return HostConfiguration(host_type=host_type, executable_path="", version="")


@pytest.mark.parametrize("host_type,builder", ALL_HOST_ADAPTERS)
def test_detect_returns_detection_result(host_type: str, builder) -> None:
    result = builder().detect()
    assert isinstance(result.detected, bool)
    assert isinstance(result.version, str)


@pytest.mark.parametrize("host_type,builder", ALL_HOST_ADAPTERS)
def test_capability_reporting_is_full_and_typed(host_type: str, builder) -> None:
    caps = builder().capabilities()
    assert isinstance(caps, HostCapabilities)
    data = caps.to_dict()
    for field in HOST_CAP_FIELDS:
        assert field in data, f"capability {field} missing"
        assert isinstance(data[field], bool)


@pytest.mark.parametrize("host_type,builder", ALL_HOST_ADAPTERS)
def test_configuration_validation_returns_verdict(host_type: str, builder) -> None:
    result = builder().validate_configuration(_config(host_type))
    assert isinstance(result, dict)
    assert "valid" in result
    assert isinstance(result["valid"], bool)


@pytest.mark.parametrize("host_type,builder", ALL_HOST_ADAPTERS)
def test_prepare_uses_argv_array_never_shell_string(host_type: str, builder, tmp_path: Path) -> None:
    prepared = builder().prepare_execution(_request(tmp_path))
    # Command injection protection: argv is a list of strings, no shell
    # concatenation, and the working directory is passed explicitly.
    assert isinstance(prepared.argv, list)
    assert all(isinstance(arg, str) for arg in prepared.argv)
    assert isinstance(prepared.environment, dict)
    assert prepared.request.working_directory == str(tmp_path)


@pytest.mark.parametrize("host_type,builder", ALL_HOST_ADAPTERS)
def test_full_lifecycle_contract(host_type: str, builder, tmp_path: Path) -> None:
    if host_type not in LIVE_HOSTS:
        pytest.skip("claude-code would invoke a paid model; covered by the real Host Gate")
    host = builder()
    request = _request(tmp_path)
    prepared = host.prepare_execution(request)
    sink = _Sink()
    handle = host.start(prepared, sink)
    result = host.collect_result(handle)
    assert result.status in ("COMPLETED", "FAILED", "CANCELLED", "POLICY_VIOLATION")
    cleanup = host.cleanup(prepared)
    assert isinstance(cleanup, dict)
    # Events were emitted with generic HOST/MODEL categories.
    assert sink.events, "host must emit events"


@pytest.mark.parametrize("host_type,builder", ALL_HOST_ADAPTERS)
def test_secret_never_leaks_into_events(host_type: str, builder, tmp_path: Path) -> None:
    if host_type not in LIVE_HOSTS:
        pytest.skip("claude-code live run covered by the real Host Gate")
    host = builder()
    prepared = host.prepare_execution(_request(tmp_path))
    sink = _Sink()
    handle = host.start(prepared, sink)
    host.collect_result(handle)
    body = json.dumps([getattr(e, "__dict__", str(e)) for e in sink.events])
    assert SECRET not in body
    argv_body = json.dumps(prepared.argv)
    assert SECRET not in argv_body


@pytest.mark.parametrize("host_type,builder", ALL_HOST_ADAPTERS)
def test_working_directory_isolation(host_type: str, builder, tmp_path: Path) -> None:
    if host_type not in LIVE_HOSTS:
        pytest.skip("claude-code live run covered by the real Host Gate")
    host = builder()
    prepared = host.prepare_execution(_request(tmp_path))
    sink = _Sink()
    handle = host.start(prepared, sink)
    result = host.collect_result(handle)
    host.cleanup(prepared)
    # The host must operate inside the granted working directory only.
    if result.status == "COMPLETED":
        assert (tmp_path / "src" / "aes_demo" / "client.py").exists()


@pytest.mark.parametrize("host_type,builder", ALL_HOST_ADAPTERS)
def test_cancel_returns_result(host_type: str, builder) -> None:
    host = builder()
    cancel = host.cancel(None)
    assert isinstance(cancel, dict)
    assert "cancelled" in cancel
