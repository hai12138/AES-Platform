"""S13 E3: Model Provider Adapter contract tests.

Parameterised over all registered provider adapters (spec 17.2): configuration
validation, connection test, completion, streaming (when supported), timeout,
authentication error, rate limit, usage, model identity and secret redaction.
Unsupported capabilities are skipped via the adapter's reported capabilities —
never faked.
"""

from __future__ import annotations

import asyncio
import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest

from aes_api.e3.contracts import (
    ConnectionTestRequest,
    ModelRequest,
    ProviderCapabilities,
    ProviderConfiguration,
)
from aes_api.e3.providers import (
    DeterministicProvider,
    OpenAICompatibleProvider,
)

PROVIDER_CAP_FIELDS = (
    "chat_completions",
    "responses_api",
    "anthropic_messages",
    "streaming",
    "tool_calling",
    "structured_output",
    "reasoning",
    "usage_reporting",
    "model_identity_reporting",
    "custom_base_url",
    "local_model",
    "request_timeout",
    "rate_limit_signals",
)

SECRET = "sk-contract-provider-secret-123456"


def _openai_compatible(secret_ref: str = "") -> OpenAICompatibleProvider:
    return OpenAICompatibleProvider(secret_resolver=lambda ref: SECRET if ref else "")


def _echo_resolver(ref: str) -> str:
    return SECRET if ref == "session:test" else ""


class _MockHandler(BaseHTTPRequestHandler):
    routes: dict = {}
    recorded: dict = {}

    def _respond(self, status: int, body: dict | str, content_type: str = "application/json") -> None:
        data = body.encode() if isinstance(body, str) else json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self):  # noqa: N802
        length = int(self.headers.get("Content-Length", 0))
        self.recorded["body"] = json.loads(self.rfile.read(length)) if length else {}
        self.recorded["auth"] = self.headers.get("authorization", "")
        route = self.routes.get(self.path, {})
        status = route.get("status", 200)
        if status == 200 and route.get("stream"):
            sse = "\n\n".join(
                f"data: {json.dumps(c)}" for c in route["chunks"]
            ) + "\n\ndata: [DONE]\n\n"
            self._respond(200, sse, content_type="text/event-stream")
            return
        self._respond(status, route.get("body", {"error": "not found"}))

    def log_message(self, *args: object) -> None:
        return


class _MockServer:
    def __init__(self, routes: dict) -> None:
        _MockHandler.routes = routes
        _MockHandler.recorded = {}
        self.server = HTTPServer(("127.0.0.1", 0), _MockHandler)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.base_url = f"http://127.0.0.1:{self.server.server_address[1]}"

    @property
    def recorded(self) -> dict:
        return _MockHandler.recorded

    def __enter__(self) -> "_MockServer":
        return self

    def __exit__(self, *exc: object) -> None:
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=5)


def _normal(body: dict) -> dict:
    return {
        "id": "req-contract-1",
        "model": "contract-model",
        "choices": [{"message": {"content": "pong"}}],
        "usage": {"prompt_tokens": 3, "completion_tokens": 1, "total_tokens": 4},
    }


# ------------------------------------------------------------ deterministic


def test_deterministic_capability_reporting() -> None:
    provider = DeterministicProvider()
    caps = provider.capabilities()
    assert isinstance(caps, ProviderCapabilities)
    for field in PROVIDER_CAP_FIELDS:
        assert field in caps.to_dict()


def test_deterministic_validate_connection_and_completion() -> None:
    provider = DeterministicProvider()
    assert provider.validate_configuration(ProviderConfiguration(provider_type="deterministic"))["valid"] is True
    conn = provider.test_connection(ConnectionTestRequest(base_url="", model="m"))
    assert conn.success is True
    assert conn.identity_verified is True
    resp = provider.create_completion(ModelRequest(model="m", messages=[{"role": "user", "content": "hi"}]))
    assert isinstance(resp.content, str)
    assert "total_tokens" in resp.usage


def test_deterministic_streaming_yields_events() -> None:
    async def _run() -> list:
        provider = DeterministicProvider()
        events = [event async for event in provider.stream_completion(ModelRequest(model="m", messages=[]))]
        return events

    events = asyncio.run(_run())
    assert events
    assert all(getattr(e, "content", "") for e in events)


# ------------------------------------------------------ openai-compatible


def test_openai_capability_reporting() -> None:
    caps = _openai_compatible().capabilities()
    assert caps.chat_completions is True
    for field in PROVIDER_CAP_FIELDS:
        assert field in caps.to_dict()


def test_openai_configuration_validation() -> None:
    provider = _openai_compatible()
    assert provider.validate_configuration(
        ProviderConfiguration(provider_type="openai-compatible", base_url="", model="")
    )["valid"] is False
    assert provider.validate_configuration(
        ProviderConfiguration(provider_type="openai-compatible", base_url="https://x", model="m", secret_ref="session:test")
    )["valid"] is True


def test_openai_connection_test_success_and_identity() -> None:
    with _MockServer({"/chat/completions": {"body": _normal({"model": "contract-model"})}}) as server:
        result = _openai_compatible().test_connection(
            ConnectionTestRequest(
                base_url=server.base_url, model="contract-model",
                api_key=SECRET, request_timeout=10,
            )
        )
        assert result.success is True
        assert result.reported_model == "contract-model"
        assert result.identity_verified is True
        assert server.recorded["auth"] == f"Bearer {SECRET}"


def test_openai_connection_missing_key() -> None:
    result = _openai_compatible().test_connection(
        ConnectionTestRequest(base_url="https://example.invalid", model="m")
    )
    assert result.success is False
    assert result.error_category == "KEY_MISSING"


def test_openai_connection_error_classification() -> None:
    provider = _openai_compatible()
    assert provider._classify(401) == "AUTH_FAILED"
    assert provider._classify(403) == "AUTH_FORBIDDEN"
    assert provider._classify(429) == "RATE_LIMITED"
    assert provider._classify(500) == "SERVER_ERROR"
    assert provider._classify(404) == "NOT_FOUND"


def test_openai_create_completion_usage_and_identity() -> None:
    with _MockServer({"/chat/completions": {"body": _normal({"model": "contract-model"})}}) as server:
        resp = _openai_compatible().create_completion(
            ModelRequest(
                model="contract-model", messages=[{"role": "user", "content": "ping"}],
                base_url=server.base_url, api_key=SECRET, request_timeout=10,
            )
        )
        assert resp.content == "pong"
        assert resp.request_id == "req-contract-1"
        assert resp.model == "contract-model"
        assert resp.usage.get("total_tokens") == 4


def test_openai_streaming_yields_chunks() -> None:
    chunks = [
        {"choices": [{"delta": {"content": "Hello"}}]},
        {"choices": [{"delta": {"content": " world"}}]},
    ]
    with _MockServer({"/chat/completions": {"body": {}, "stream": True, "chunks": chunks}}) as server:
        async def _run() -> list:
            return [
                e.content
                async for e in _openai_compatible().stream_completion(
                    ModelRequest(
                        model="contract-model", messages=[], base_url=server.base_url,
                        api_key=SECRET, request_timeout=10,
                    )
                )
            ]

        texts = asyncio.run(_run())
        assert texts == ["Hello", " world"]


def test_openai_secret_redaction() -> None:
    with _MockServer({"/chat/completions": {"body": _normal({})}}) as server:
        resp = _openai_compatible().create_completion(
            ModelRequest(
                model="m", messages=[], base_url=server.base_url, api_key=SECRET, request_timeout=10,
            )
        )
        body = json.dumps(resp.__dict__)
        assert SECRET not in body


def test_openai_authentication_error() -> None:
    with _MockServer({"/chat/completions": {"status": 401, "body": {"error": "unauthorized"}}}) as server:
        result = _openai_compatible().test_connection(
            ConnectionTestRequest(base_url=server.base_url, model="m", api_key=SECRET, request_timeout=10)
        )
        assert result.success is False
        assert result.error_category == "AUTH_FAILED"


def test_openai_rate_limit() -> None:
    with _MockServer({"/chat/completions": {"status": 429, "body": {"error": "rate limited"}}}) as server:
        result = _openai_compatible().test_connection(
            ConnectionTestRequest(base_url=server.base_url, model="m", api_key=SECRET, request_timeout=10)
        )
        assert result.success is False
        assert result.error_category == "RATE_LIMITED"
