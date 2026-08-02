"""S11 integration: MCP stdio and streamable HTTP transports."""

from __future__ import annotations

import asyncio
import json
import os
import socket
import sys
import threading
import time

from mcp import ClientSession
from mcp.client.stdio import StdioServerParameters, stdio_client
from mcp.client.streamable_http import streamable_http_client

from tests.fixtures.hosts_helpers import build_mcp_harness


def _free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def test_stdio_session_tools_resources_prompts(tmp_path) -> None:
    home = tmp_path / "aes-home"
    home.mkdir()
    harness = build_mcp_harness(tmp_path, home=home)
    harness["handle"].close()
    env = dict(os.environ)
    env["AES_HOME"] = str(home)
    params = StdioServerParameters(
        command=sys.executable,
        args=["-m", "aes_cli.cli", "mcp", "serve", "--transport", "stdio"],
        env=env,
    )

    async def run() -> None:
        async with stdio_client(params) as (read, write):
            async with ClientSession(read, write) as session:
                init = await session.initialize()
                assert init.protocol_version in ("2026-07-28", "2025-11-25")
                tools = await session.list_tools()
                tool_names = {tool.name for tool in tools.tools}
                assert len(tool_names) >= 40
                assert "aes_workflow_list" in tool_names
                assert "aes_evaluation_run" in tool_names
                result = await session.call_tool("aes_workflow_list", {})
                text = result.content[0].text
                envelope = json.loads(text)
                assert envelope["status"] == "SUCCESS"
                assert len(envelope["result"]["result"]["workflows"]) == 16
                resources = await session.list_resources()
                uris = {r.uri for r in resources.resources}
                assert "aes://workflows/{workflow_id}/{version}" in uris
                resource = await session.read_resource(
                    "aes://workflows/WF-AES-AUDIT-PROJECT/1.0.0"
                )
                assert resource.contents[0].text
                prompts = await session.list_prompts()
                names = {p.name for p in prompts.prompts}
                assert "aes-explain-rule" in names
                prompt = await session.get_prompt(
                    "aes-explain-rule", {"rule_id": "AES-600-001"}
                )
                assert "AES-600-001" in prompt.messages[0].content.text

    asyncio.run(run())


def test_http_transport_session(tmp_path) -> None:
    harness = build_mcp_harness(tmp_path)
    port = _free_port()
    started = threading.Event()

    def serve() -> None:
        import uvicorn

        config = uvicorn.Config(
            harness["server"].http_app(),
            host="127.0.0.1",
            port=port,
            log_level="error",
        )
        runner = uvicorn.Server(config)
        started.set()
        asyncio.run(runner.serve())

    server_thread = threading.Thread(target=serve, daemon=True)
    server_thread.start()
    started.wait(timeout=5)
    deadline = time.time() + 20
    while time.time() < deadline:
        with socket.socket() as probe:
            if probe.connect_ex(("127.0.0.1", port)) == 0:
                break
        time.sleep(0.1)

    async def run() -> None:
        async with streamable_http_client(f"http://127.0.0.1:{port}/mcp") as (read, write):
            async with ClientSession(read, write) as session:
                init = await session.initialize()
                assert init.protocol_version in ("2026-07-28", "2025-11-25")
                tools = await session.list_tools()
                assert len(tools.tools) >= 40
                result = await session.call_tool("aes_standard_list", {})
                envelope = json.loads(result.content[0].text)
                assert envelope["status"] == "SUCCESS"

    asyncio.run(run())
    server_thread.join(timeout=5)
    harness["handle"].close()
