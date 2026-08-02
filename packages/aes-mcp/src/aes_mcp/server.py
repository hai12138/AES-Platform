"""MCPServer: wires the AES services into the official MCP SDK (S11 §6-§7)."""

from __future__ import annotations

import asyncio
import json
import logging
import time
from pathlib import Path
from typing import Any

from mcp import types as mcp_types
from mcp.server import Server
from mcp.server.stdio import stdio_server

from aes_mcp.audit import AuditLogger
from aes_mcp.envelope import RedactionPolicy, ResultEnvelope
from aes_mcp.errors import NotFoundError, ResultStatus
from aes_mcp.handles import OperationHandleStore
from aes_mcp.model import ToolSpec
from aes_mcp.prompts import PromptRegistry
from aes_mcp.protocol import ProtocolCompatibilityLayer
from aes_mcp.resources import ResourceRegistry
from aes_mcp.services import AesServices
from aes_mcp.tools import ToolContext, ToolRegistry
from aes_mcp.version import MCP_SERVER_VERSION, PROTOCOL_VERSIONS

logger = logging.getLogger("aes_mcp.server")


class HttpSecurityMiddleware:
    """ASGI middleware for the Streamable HTTP transport.

    - Rejects non-loopback Host headers.
    - Validates Origin against the same-host policy (no cross-origin browser use).
    - Enforces a local bearer token (except the health endpoint).
    - Enforces the maximum request body size.
    """

    def __init__(
        self,
        app: Any,
        *,
        token: str = "",
        allowed_hosts: tuple[str, ...] = ("127.0.0.1", "localhost", "[::1]", "::1"),
        allowed_origins: tuple[str, ...] = (),
        max_body_bytes: int = 1024 * 1024,
    ) -> None:
        self.app = app
        self.token = token
        self.allowed_hosts = allowed_hosts
        self.allowed_origins = allowed_origins
        self.max_body_bytes = max_body_bytes

    async def __call__(self, scope: dict[str, Any], receive: Any, send: Any) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        headers = {k.decode("latin1").lower(): v.decode("latin1") for k, v in scope.get("headers", [])}
        path = scope.get("path", "/")
        host = headers.get("host", "")
        host_name = host.split(":")[0].strip("[]") if host else ""
        if host_name and host_name not in self.allowed_hosts:
            return await self._respond(send, 403, {"error": "host not allowed"})
        origin = headers.get("origin", "")
        if origin:
            if self.allowed_origins and origin not in self.allowed_origins:
                return await self._respond(send, 403, {"error": "origin not allowed"})
            if not self.allowed_origins and "://" in origin:
                parsed_host = origin.split("://", 1)[1].split("/", 1)[0]
                if parsed_host.split(":")[0].strip("[]") not in self.allowed_hosts:
                    return await self._respond(send, 403, {"error": "origin not allowed"})
        if path == "/health":
            return await self._respond(send, 200, {"status": "ok"})
        if self.token:
            auth = headers.get("authorization", "")
            expected = f"Bearer {self.token}"
            if auth != expected:
                return await self._respond(send, 401, {"error": "unauthorized"})
        content_length = headers.get("content-length", "")
        if content_length and content_length.isdigit() and int(content_length) > self.max_body_bytes:
            return await self._respond(send, 413, {"error": "request body too large"})
        await self.app(scope, receive, send)

    @staticmethod
    async def _respond(send: Any, status: int, payload: dict[str, Any]) -> None:
        body = json.dumps(payload).encode("utf-8")
        await send(
            {
                "type": "http.response.start",
                "status": status,
                "headers": [
                    (b"content-type", b"application/json"),
                    (b"content-length", str(len(body)).encode("ascii")),
                ],
            }
        )
        await send({"type": "http.response.body", "body": body})


class RateLimiter:
    """Simple per-tool sliding-window rate limiter."""

    def __init__(self, *, window_seconds: float = 60.0, max_calls: int = 600) -> None:
        self.window_seconds = window_seconds
        self.max_calls = max_calls
        self._stamps: dict[str, list[float]] = {}

    async def acquire(self, tool_id: str) -> bool:
        now = time.monotonic()
        stamps = self._stamps.setdefault(tool_id, [])
        while stamps and stamps[0] <= now - self.window_seconds:
            stamps.pop(0)
        if len(stamps) >= self.max_calls:
            return False
        stamps.append(now)
        return True


class MCPServer:
    """AES MCP server over the official Python MCP SDK.

    - STDIO transport: stdout carries protocol messages only.
    - Streamable HTTP transport: default 127.0.0.1, token auth, origin/host checks.
    - Tools/resources/prompts are registered from the AES registries.
    """

    def __init__(
        self,
        services: AesServices,
        *,
        tool_registry: ToolRegistry | None = None,
        resource_registry: ResourceRegistry | None = None,
        prompt_registry: PromptRegistry | None = None,
        protocol_layer: ProtocolCompatibilityLayer | None = None,
        audit_logger: AuditLogger | None = None,
        handle_store: OperationHandleStore | None = None,
        redactor: RedactionPolicy | None = None,
        allowed_roots: list[Path] | None = None,
        host: str = "aes-mcp",
        adapter: str = "aes-mcp",
        concurrency_limit: int = 8,
        tool_timeout: float = 300.0,
        max_request_body_bytes: int = 1024 * 1024,
        http_token: str = "",
    ) -> None:
        self.services = services
        self.tool_registry = tool_registry or ToolRegistry(services)
        self.resource_registry = resource_registry or ResourceRegistry(services)
        self.prompt_registry = prompt_registry or PromptRegistry()
        self.protocol_layer = protocol_layer or ProtocolCompatibilityLayer()
        self.audit_logger = audit_logger or AuditLogger()
        self.handle_store = handle_store or OperationHandleStore()
        self.redactor = redactor or RedactionPolicy()
        self.allowed_roots = [Path(p).expanduser().resolve() for p in (allowed_roots or [])]
        self.host = host
        self.adapter = adapter
        self.concurrency_limit = concurrency_limit
        self.tool_timeout = tool_timeout
        self.max_request_body_bytes = max_request_body_bytes
        self.http_token = http_token
        self._semaphore = asyncio.Semaphore(concurrency_limit)
        self._rate_limiter = RateLimiter()

        self.server = Server(
            name="aes-mcp",
            version=MCP_SERVER_VERSION,
            instructions=(
                "AES Lab MCP server. Tools return a uniform Result Envelope with "
                "status SUCCESS/PARTIAL/REVIEW_REQUIRED/APPROVAL_REQUIRED/BLOCKED/... "
                "STATE_CHANGE and EXECUTION tools require an approved operation handle."
            ),
            on_list_tools=self._on_list_tools,
            on_call_tool=self._on_call_tool,
            on_list_resources=self._on_list_resources,
            on_read_resource=self._on_read_resource,
            on_list_prompts=self._on_list_prompts,
            on_get_prompt=self._on_get_prompt,
        )

    # ------------------------------------------------------------- handlers

    async def _on_list_tools(
        self,
        _ctx: Any,
        _params: mcp_types.PaginatedRequestParams | None,
    ) -> mcp_types.ListToolsResult:
        tools = []
        for item in self.tool_registry.list():
            tools.append(
                mcp_types.Tool(
                    name=item["tool_id"],
                    title=item["title"],
                    description=item["description"],
                    inputSchema=item["input_schema"],
                )
            )
        return mcp_types.ListToolsResult(tools=tools)

    async def _on_call_tool(
        self,
        ctx: Any,
        params: mcp_types.CallToolRequestParams,
    ) -> mcp_types.CallToolResult:
        tool_id = params.name
        arguments = params.arguments or {}
        request = {
            "trace_id": f"TRC-{int(time.time()*1000)}",
            "request_id": f"REQ-{int(time.time()*1000)}",
        }
        async with self._semaphore:
            if not await self._rate_limiter.acquire(tool_id):
                envelope = ResultEnvelope(
                    tool_id=tool_id,
                    tool_version="0",
                    status=ResultStatus.BLOCKED,
                    result=None,
                    diagnostics=[{"message": "rate limit exceeded for tool"}],
                    request_id=request["request_id"],
                    trace_id=request["trace_id"],
                )
                return self._envelope_to_result(envelope, tool_id)
            tool_ctx = ToolContext(
                host=self.host,
                adapter=self.adapter,
                protocol_version=getattr(ctx, "protocol_version", ""),
                approval_token=arguments.pop("_approval_token", "") or "",
                handle_store=self.handle_store,
                integration_backend=self.services.integration_backend,
                allowed_roots=self.allowed_roots,
            )
            try:
                envelope = await asyncio.wait_for(
                    asyncio.to_thread(
                        self.tool_registry.call, tool_id, arguments, tool_ctx
                    ),
                    timeout=self.tool_timeout,
                )
            except asyncio.TimeoutError:
                envelope = ResultEnvelope(
                    tool_id=tool_id,
                    tool_version=self._version_for(tool_id),
                    status=ResultStatus.TIMEOUT,
                    diagnostics=[{"message": f"tool {tool_id} timed out"}],
                    request_id=request["request_id"],
                    trace_id=request["trace_id"],
                )
            self.audit_logger.record(
                trace_id=envelope.trace_id,
                request_id=envelope.request_id,
                host=self.host,
                adapter=self.adapter,
                tool=tool_id,
                permission_decision=envelope.result.get("permission_decision", "n/a")
                if isinstance(envelope.result, dict)
                else "n/a",
            )
            return self._envelope_to_result(envelope, tool_id)

    def _version_for(self, tool_id: str) -> str:
        spec = self.tool_registry.spec(tool_id)
        return spec.version if spec else "0"

    def _envelope_to_result(
        self, envelope: ResultEnvelope, tool_id: str
    ) -> mcp_types.CallToolResult:
        payload = envelope.to_dict(redactor=self.redactor)
        is_error = envelope.status not in (ResultStatus.SUCCESS.value, ResultStatus.PARTIAL.value)
        return mcp_types.CallToolResult(
            content=[
                mcp_types.TextContent(
                    type="text",
                    text=json.dumps(payload, ensure_ascii=False, default=str),
                )
            ],
            isError=is_error,
        )

    async def _on_list_resources(
        self,
        _ctx: Any,
        _params: mcp_types.PaginatedRequestParams | None,
    ) -> mcp_types.ListResourcesResult:
        resources = [
            mcp_types.Resource(
                uri=spec.uri,
                name=spec.name,
                description=spec.description,
                mimeType=spec.mime_type,
            )
            for spec in self.resource_registry.list()
        ]
        return mcp_types.ListResourcesResult(resources=resources)

    async def _on_read_resource(
        self,
        _ctx: Any,
        params: mcp_types.ReadResourceRequestParams,
    ) -> mcp_types.ReadResourceResult:
        try:
            payload = await asyncio.to_thread(
                self.resource_registry.resolve, params.uri
            )
        except NotFoundError:
            payload = {"error": "resource not found", "uri": params.uri}
        return mcp_types.ReadResourceResult(
            contents=[
                mcp_types.TextResourceContents(
                    uri=params.uri,
                    mimeType="application/json",
                    text=json.dumps(self.redactor.redact(payload), ensure_ascii=False, default=str),
                )
            ]
        )

    async def _on_list_prompts(
        self,
        _ctx: Any,
        _params: mcp_types.PaginatedRequestParams | None,
    ) -> mcp_types.ListPromptsResult:
        prompts = []
        for item in self.prompt_registry.list():
            prompts.append(
                mcp_types.Prompt(
                    name=item["prompt_id"],
                    title=item["title"],
                    description=item["description"],
                    arguments=[
                        mcp_types.PromptArgument(
                            name=name,
                            description=description,
                            required=name in item.get("arguments", {}),
                        )
                        for name, description in item.get("arguments", {}).items()
                    ],
                )
            )
        return mcp_types.ListPromptsResult(prompts=prompts)

    async def _on_get_prompt(
        self,
        _ctx: Any,
        params: mcp_types.GetPromptRequestParams,
    ) -> mcp_types.GetPromptResult:
        rendered = await asyncio.to_thread(
            self.prompt_registry.render, params.name, params.arguments or {}
        )
        return mcp_types.GetPromptResult(
            description=rendered["description"],
            messages=[
                mcp_types.PromptMessage(
                    role="user",
                    content=mcp_types.TextContent(
                        type="text", text=rendered["messages"][0]["content"]["text"]
                    ),
                )
            ],
        )

    # ------------------------------------------------------------- transports

    async def serve_stdio(self) -> None:
        """Serve one stdio session; stdout stays protocol-clean."""
        async with stdio_server() as (read_stream, write_stream):
            init_options = self.server.create_initialization_options()
            await self.server.run(read_stream, write_stream, init_options)

    def http_app(self) -> Any:
        """Return the ASGI app for Streamable HTTP."""
        return HttpSecurityMiddleware(
            self.server.streamable_http_app(),
            token=self.http_token,
            max_body_bytes=self.max_request_body_bytes,
        )

    # ------------------------------------------------------------- diagnostics

    def protocol_check(self) -> dict[str, Any]:
        negotiation = self.protocol_layer.record().to_dict()
        return {
            "server_version": MCP_SERVER_VERSION,
            "sdk_version": __import__("aes_mcp.version", fromlist=["SDK_VERSION"]).SDK_VERSION,
            "supported_protocol_versions": list(PROTOCOL_VERSIONS),
            "negotiated": negotiation,
            "tasks_status": "UNSUPPORTED_BY_SDK",
            "tools": len(self.tool_registry.list()),
            "resources": len(self.resource_registry.list()),
            "prompts": len(self.prompt_registry.list()),
            "diagnostics": self.protocol_layer.diagnostics(),
        }

    def doctor(self) -> dict[str, Any]:
        return {
            "server_version": MCP_SERVER_VERSION,
            "sdk_available": True,
            "protocols": list(PROTOCOL_VERSIONS),
            "tool_count": len(self.tool_registry.list()),
            "resource_count": len(self.resource_registry.list()),
            "prompt_count": len(self.prompt_registry.list()),
            "allowed_project_roots": [str(p) for p in self.allowed_roots],
            "concurrency_limit": self.concurrency_limit,
            "tool_timeout": self.tool_timeout,
            "audit_records": len(self.audit_logger.records()),
        }


async def serve_http(
    server: MCPServer,
    *,
    host: str = "127.0.0.1",
    port: int = 8765,
    token: str = "",
) -> None:
    """Serve Streamable HTTP via uvicorn (default loopback only)."""
    import uvicorn

    if host not in ("127.0.0.1", "localhost", "::1"):
        raise ValueError(
            f"refusing to bind MCP server to non-loopback host {host!r}; "
            "public exposure requires an explicit --allow-public flag"
        )
    server.http_token = token
    config = uvicorn.Config(server.http_app(), host=host, port=port, log_level="warning")
    runner = uvicorn.Server(config)
    await runner.serve()
