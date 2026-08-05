"""S13 E3 model provider adapters and provider profiles.

DeterministicProvider is offline for tests; OpenAICompatibleProvider speaks the
OpenAI ``/chat/completions`` protocol and is configured through a ProviderProfile
(no per-vendor branches). Secret references are resolved on demand and never
persisted in plaintext.
"""

from __future__ import annotations

import asyncio
import json
import os
import time
import urllib.error
import urllib.request
from typing import Any, AsyncIterator

from aes_api.e3.contracts import (
    ConnectionTestRequest,
    ConnectionTestResult,
    ModelEvent,
    ModelProviderAdapter,
    ModelRequest,
    ModelResponse,
    ProviderCapabilities,
    ProviderConfiguration,
    ProviderProfile,
)


class DeterministicProvider:
    """Offline deterministic provider for tests (no network, no model)."""

    provider_type = "deterministic"

    def validate_configuration(self, configuration: ProviderConfiguration) -> dict[str, Any]:
        return {"valid": True, "issues": []}

    def capabilities(self) -> ProviderCapabilities:
        return ProviderCapabilities(
            chat_completions=True,
            model_identity_reporting=True,
            local_model=True,
            request_timeout=True,
        )

    def test_connection(self, request: ConnectionTestRequest) -> ConnectionTestResult:
        return ConnectionTestResult(
            success=True,
            requested_model=request.model,
            reported_model=request.model or "deterministic",
            latency_ms=0,
            request_id="det-0000",
            identity_verified=True,
        )

    def create_completion(self, request: ModelRequest) -> ModelResponse:
        return ModelResponse(
            model=request.model or "deterministic",
            request_id="det-0001",
            content="deterministic echo",
            usage={"total_tokens": 1},
        )

    async def stream_completion(self, request: ModelRequest) -> AsyncIterator[ModelEvent]:
        yield ModelEvent(event_type="text", model=request.model, content="deterministic echo")


def _host(base_url: str) -> str:
    try:
        from urllib.parse import urlparse

        return urlparse(base_url).netloc
    except Exception:  # noqa: BLE001
        return ""


class OpenAICompatibleProvider:
    """OpenAI ``/chat/completions`` protocol provider (profile-driven)."""

    provider_type = "openai-compatible"

    def __init__(self, secret_resolver: Any) -> None:
        self._secret_resolver = secret_resolver  # callable(secret_ref) -> str

    def validate_configuration(self, configuration: ProviderConfiguration) -> dict[str, Any]:
        issues = []
        if not configuration.base_url:
            issues.append("base_url 不能为空")
        if not configuration.model:
            issues.append("model 不能为空")
        if configuration.secret_ref and not self._secret_resolver(configuration.secret_ref):
            issues.append("secret_ref 无法解析")
        return {"valid": not issues, "issues": issues}

    def capabilities(self) -> ProviderCapabilities:
        return ProviderCapabilities(
            chat_completions=True,
            streaming=True,
            tool_calling=True,
            model_identity_reporting=True,
            custom_base_url=True,
            request_timeout=True,
            rate_limit_signals=True,
        )

    def test_connection(self, request: ConnectionTestRequest) -> ConnectionTestResult:
        key = request.api_key or self._secret_resolver(request.secret_ref)
        if not key:
            return ConnectionTestResult(
                success=False, requested_model=request.model,
                error_category="KEY_MISSING", error="缺少 API Key",
            )
        started = time.monotonic()
        # Some Anthropic-compatible services (e.g. Xiaomi MiMo, DeepSeek via
        # the Anthropic env convention) expose /v1/messages instead of the
        # OpenAI /chat/completions path. Fall back generically on 404.
        attempts = [
            ("/chat/completions", {"Authorization": f"Bearer {key}"}),
            ("/v1/messages", {"x-api-key": key, "anthropic-version": "2023-06-01"}),
        ]
        for path, headers in attempts:
            url = request.base_url.rstrip("/") + path
            body = {
                "model": request.model,
                "max_tokens": 16,
                "messages": [{"role": "user", "content": "ping"}],
            }
            req = urllib.request.Request(
                url,
                data=json.dumps(body).encode(),
                headers={"Content-Type": "application/json", **headers},
                method="POST",
            )
            try:
                with urllib.request.urlopen(req, timeout=request.request_timeout) as resp:
                    latency_ms = round((time.monotonic() - started) * 1000)
                    raw = resp.read().decode("utf-8", errors="replace")
                    data = json.loads(raw)
                    break
            except urllib.error.HTTPError as exc:
                if exc.code == 404 and path != attempts[-1][0]:
                    continue
                return ConnectionTestResult(
                    success=False, requested_model=request.model,
                    base_url_host=_host(request.base_url),
                    latency_ms=round((time.monotonic() - started) * 1000),
                    error_category=self._classify(exc.code), error=f"HTTP {exc.code}",
                )
            except Exception:  # noqa: BLE001
                return ConnectionTestResult(
                    success=False, requested_model=request.model,
                    base_url_host=_host(request.base_url),
                    latency_ms=round((time.monotonic() - started) * 1000),
                    error_category="CONNECTION_ERROR", error="无法连接模型服务",
                )
        else:
            return ConnectionTestResult(
                success=False, requested_model=request.model,
                base_url_host=_host(request.base_url),
                latency_ms=round((time.monotonic() - started) * 1000),
                error_category="CONNECTION_ERROR", error="所有协议端点均失败",
            )
        reported = data.get("model", "")
        request_id = data.get("id", "") or data.get("request_id", "")
        return ConnectionTestResult(
            success=True,
            requested_model=request.model,
            reported_model=reported,
            base_url_host=_host(request.base_url),
            latency_ms=round((time.monotonic() - started) * 1000),
            request_id=request_id,
            identity_verified=reported == request.model,
        )

    def create_completion(self, request: ModelRequest) -> ModelResponse:
        key = request.api_key or self._secret_resolver(request.secret_ref)
        if not request.base_url:
            raise NotImplementedError("create_completion requires a configured base_url")
        if not key:
            raise ValueError("create_completion requires an API key")
        url = request.base_url.rstrip("/") + "/chat/completions"
        body = {
            "model": request.model,
            "max_tokens": request.max_tokens,
            "temperature": request.temperature,
            "messages": request.messages,
        }
        req = urllib.request.Request(
            url,
            data=json.dumps(body).encode(),
            headers={"Content-Type": "application/json", "Authorization": f"Bearer {key}"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=request.request_timeout) as resp:
                data = json.loads(resp.read().decode("utf-8", errors="replace"))
        except urllib.error.HTTPError as exc:
            raise RuntimeError(f"HTTP {exc.code}") from exc
        choices = data.get("choices") or [{}]
        message = (choices[0].get("message") or {}) if choices else {}
        return ModelResponse(
            model=data.get("model", request.model),
            request_id=data.get("id", ""),
            content=message.get("content", ""),
            usage=data.get("usage", {}) or {},
        )

    async def stream_completion(self, request: ModelRequest) -> AsyncIterator[ModelEvent]:
        key = request.api_key or self._secret_resolver(request.secret_ref)
        if not request.base_url:
            raise NotImplementedError("stream_completion requires a configured base_url")
        if not key:
            raise ValueError("stream_completion requires an API key")
        url = request.base_url.rstrip("/") + "/chat/completions"
        body = {
            "model": request.model,
            "max_tokens": request.max_tokens,
            "temperature": request.temperature,
            "messages": request.messages,
            "stream": True,
        }
        req = urllib.request.Request(
            url,
            data=json.dumps(body).encode(),
            headers={"Content-Type": "application/json", "Authorization": f"Bearer {key}"},
            method="POST",
        )

        def _read() -> list[str]:
            chunks: list[str] = []
            with urllib.request.urlopen(req, timeout=request.request_timeout) as resp:
                for raw in resp:
                    line = raw.decode("utf-8", errors="replace").strip()
                    if not line.startswith("data:"):
                        continue
                    payload = line[5:].strip()
                    if payload == "[DONE]":
                        break
                    try:
                        chunk = json.loads(payload)
                    except json.JSONDecodeError:
                        continue
                    delta = ((chunk.get("choices") or [{}])[0].get("delta") or {})
                    text = delta.get("content", "")
                    if text:
                        chunks.append(text)
            return chunks

        loop = asyncio.get_running_loop()
        chunks = await loop.run_in_executor(None, _read)
        for text in chunks:
            yield ModelEvent(event_type="text", model=request.model, content=text)

    @staticmethod
    def _classify(code: int) -> str:
        if code == 401:
            return "AUTH_FAILED"
        if code == 403:
            return "AUTH_FORBIDDEN"
        if code == 404:
            return "NOT_FOUND"
        if code == 429:
            return "RATE_LIMITED"
        if code >= 500:
            return "SERVER_ERROR"
        return "HTTP_ERROR"


# ------------------------------------------------------------------ profiles


def default_provider_profiles() -> list[ProviderProfile]:
    """Built-in provider profiles (data, not code branches)."""
    return [
        ProviderProfile(
            profile_id="xiaomi-mimo",
            adapter_type="openai-compatible",
            display_name="Xiaomi MiMo",
            default_base_url="",  # provided by the user / env at configuration time
            supported_models=[],
        ),
        ProviderProfile(
            profile_id="custom-openai",
            adapter_type="openai-compatible",
            display_name="Custom OpenAI-Compatible",
            default_base_url="",
            supported_models=[],
        ),
        ProviderProfile(
            profile_id="deterministic",
            adapter_type="deterministic",
            display_name="Deterministic (offline)",
            default_base_url="",
            supported_models=["deterministic"],
        ),
    ]


def env_secret_resolver(ref: str, session_keys: dict[str, str]) -> str:
    """Resolve a secret reference; refs are like env:NAME or session:<id>."""
    if ref.startswith("env:"):
        return os.environ.get(ref[4:], "")
    if ref.startswith("session:"):
        return session_keys.get(ref, "")
    return ""
