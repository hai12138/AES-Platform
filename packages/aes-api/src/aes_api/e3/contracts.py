"""S13 E3 generic adapter contracts.

Agent Host and Model Provider are protocol abstractions. No brand-specific
behaviour may live outside an adapter/profile implementation.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, AsyncIterator, Protocol


# ---------------------------------------------------------------- host


class ProviderControlMode(str, Enum):
    AES_MANAGED = "AES_MANAGED"
    HOST_MANAGED = "HOST_MANAGED"
    HOST_FIXED = "HOST_FIXED"
    UNSUPPORTED = "UNSUPPORTED"


@dataclass
class HostCapabilities:
    structured_events: bool = False
    streaming_output: bool = False
    session_resume: bool = False
    working_directory: bool = False
    allowed_file_scope: bool = False
    tool_allowlist: bool = False
    tool_denylist: bool = False
    model_selection: bool = False
    provider_selection: bool = False
    request_budget: bool = False
    cancellation: bool = False
    process_tree_control: bool = False
    native_diff: bool = False
    native_test_execution: bool = False
    project_configuration: bool = False
    global_configuration_required: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {name: value for name, value in self.__dict__.items()}


@dataclass
class HostDetectionResult:
    detected: bool
    executable_path: str = ""
    version: str = ""
    message: str = ""


@dataclass
class HostConfiguration:
    host_type: str
    executable_path: str = ""
    version: str = ""
    payload: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "host_type": self.host_type,
            "executable_path": self.executable_path,
            "version": self.version,
            "payload": self.payload,
        }


@dataclass
class HostExecutionRequest:
    """Request to run a task on a host within a working directory."""

    task_goal: str
    working_directory: str
    files_allowed: list[str]
    files_forbidden: list[str]
    test_command: str = ""
    model: str = ""
    provider_type: str = ""
    provider_profile: str = ""
    provider_control_mode: ProviderControlMode = ProviderControlMode.HOST_MANAGED
    max_model_requests: int = 20
    allow_paid_overage: bool = False
    # Resolved provider details for hosts that let AES manage the provider.
    # The api_key is only ever held in memory for the duration of the run.
    provider_base_url: str = ""
    provider_api_key: str = ""
    provider_model: str = ""
    extra_environment: dict[str, str] = field(default_factory=dict)


@dataclass
class PreparedExecution:
    handle: str
    request: HostExecutionRequest
    argv: list[str] = field(default_factory=list)
    environment: dict[str, str] = field(default_factory=dict)


@dataclass
class HostExecutionEvent:
    event_type: str
    category: str = "HOST"
    phase: str = ""
    status: str = ""
    message: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)
    # Event origin label: "coding-agent" | "aes-test-executor" |
    # "aes-reviewer" | "aes". Empty falls back to the sink's default.
    source: str = ""


class ExecutionEventSink(Protocol):
    def emit(self, event: HostExecutionEvent) -> None: ...


@dataclass
class HostExecutionResult:
    status: str  # COMPLETED | FAILED | CANCELLED | POLICY_VIOLATION
    model_request_count: int = 0
    reported_model: str = ""
    policy_violation: dict[str, Any] = field(default_factory=dict)
    message: str = ""


class AgentHostAdapter(Protocol):
    host_type: str

    def detect(self) -> HostDetectionResult: ...

    def validate_configuration(self, configuration: HostConfiguration) -> dict[str, Any]: ...

    def capabilities(self) -> HostCapabilities: ...

    def prepare_execution(self, request: HostExecutionRequest) -> PreparedExecution: ...

    def start(
        self,
        execution: PreparedExecution,
        event_sink: ExecutionEventSink,
    ) -> "HostExecutionHandle": ...

    def cancel(self, handle: "HostExecutionHandle") -> dict[str, Any]: ...

    def collect_result(self, handle: "HostExecutionHandle") -> HostExecutionResult: ...

    def cleanup(self, execution: PreparedExecution) -> dict[str, Any]: ...


class HostExecutionHandle(Protocol):
    def is_alive(self) -> bool: ...


# -------------------------------------------------------------- provider


@dataclass
class ProviderCapabilities:
    chat_completions: bool = False
    responses_api: bool = False
    anthropic_messages: bool = False
    streaming: bool = False
    tool_calling: bool = False
    structured_output: bool = False
    reasoning: bool = False
    usage_reporting: bool = False
    model_identity_reporting: bool = False
    custom_base_url: bool = False
    local_model: bool = False
    request_timeout: bool = False
    rate_limit_signals: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {name: value for name, value in self.__dict__.items()}


@dataclass
class ProviderConfiguration:
    provider_type: str
    profile_id: str = ""
    base_url: str = ""
    model: str = ""
    secret_ref: str = ""
    request_timeout: int = 30
    payload: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "provider_type": self.provider_type,
            "profile_id": self.profile_id,
            "base_url": self.base_url,
            "model": self.model,
            "secret_ref": self.secret_ref,
            "request_timeout": self.request_timeout,
            "payload": self.payload,
        }


@dataclass
class ConnectionTestRequest:
    base_url: str
    model: str
    secret_ref: str = ""
    api_key: str = ""  # resolved at call time, never persisted
    request_timeout: int = 30


@dataclass
class ConnectionTestResult:
    success: bool
    requested_model: str
    reported_model: str = ""
    base_url_host: str = ""
    latency_ms: int = 0
    request_id: str = ""
    error_category: str = ""
    error: str = ""
    identity_verified: bool = False


@dataclass
class ModelRequest:
    model: str
    messages: list[dict[str, Any]]
    max_tokens: int = 16
    temperature: float = 0.0
    # Endpoint carried per request (same pattern as ConnectionTestRequest) so a
    # single adapter instance can serve any configured endpoint. Secrets are
    # resolved at call time and never persisted or logged.
    base_url: str = ""
    secret_ref: str = ""
    api_key: str = ""
    request_timeout: int = 30


@dataclass
class ModelResponse:
    model: str
    request_id: str
    content: str
    usage: dict[str, Any] = field(default_factory=dict)


@dataclass
class ModelEvent:
    event_type: str
    model: str = ""
    content: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)


class ModelProviderAdapter(Protocol):
    provider_type: str

    def validate_configuration(self, configuration: ProviderConfiguration) -> dict[str, Any]: ...

    def capabilities(self) -> ProviderCapabilities: ...

    def test_connection(self, request: ConnectionTestRequest) -> ConnectionTestResult: ...

    def create_completion(self, request: ModelRequest) -> ModelResponse: ...

    def stream_completion(self, request: ModelRequest) -> AsyncIterator[ModelEvent]: ...


# ---------------------------------------------------------------- profile


@dataclass
class ProviderProfile:
    profile_id: str
    adapter_type: str
    display_name: str
    default_base_url: str = ""
    supported_models: list[str] = field(default_factory=list)
    payload: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "profile_id": self.profile_id,
            "adapter_type": self.adapter_type,
            "display_name": self.display_name,
            "default_base_url": self.default_base_url,
            "supported_models": self.supported_models,
            "payload": self.payload,
        }
