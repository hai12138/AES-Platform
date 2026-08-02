"""S11 security tests: injection, paths, stdout pollution, HTTP hardening."""

from __future__ import annotations

import asyncio
import json
import os
import queue
import subprocess
import sys
import threading
import time
from pathlib import Path

import httpx2 as httpx
import pytest
from typer.testing import CliRunner

from aes_adapters.config import (
    ConfigError,
    extract_managed_block,
    resolve_safe,
    upsert_managed_block,
)
from aes_mcp.envelope import RedactionPolicy
from aes_mcp.server import HttpSecurityMiddleware, RateLimiter
from tests.fixtures.hosts_helpers import build_mcp_harness


def test_forbidden_tools_cannot_be_combined() -> None:
    from aes_mcp.tools import ALL_TOOL_SPECS

    props: dict[str, list[str]] = {}
    for spec in ALL_TOOL_SPECS:
        props[spec.tool_id] = list(spec.input_schema.get("properties", {}))
    dangerous = {"command", "script", "shell", "sql", "executable", "path"}
    for tool_id, tool_props in props.items():
        overlap = dangerous.intersection(tool_props)
        assert not overlap, f"{tool_id} accepts dangerous parameters {overlap}"


def test_stdout_never_polluted_by_logs(tmp_path: Path) -> None:
    home = tmp_path / "aes-home"
    home.mkdir()
    build_mcp_harness(tmp_path, home=home, build_skills=False)
    env = dict(os.environ)
    env["AES_HOME"] = str(home)
    process = subprocess.Popen(
        [sys.executable, "-m", "aes_cli.cli", "mcp", "serve", "--transport", "stdio"],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        env=env,
        text=True,
    )
    initialize = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "initialize",
        "params": {
            "protocolVersion": "2026-07-28",
            "capabilities": {},
            "clientInfo": {"name": "pollution-test", "version": "1"},
        },
    }
    assert process.stdin is not None
    process.stdin.write(json.dumps(initialize) + "\n")
    process.stdin.flush()
    process.stdin.write('{"jsonrpc":"2.0","method":"notifications/initialized"}\n')
    process.stdin.flush()
    process.stdin.write('{"jsonrpc":"2.0","id":2,"method":"tools/list","params":{}}\n')
    process.stdin.flush()
    lines: list[str] = []
    collected: queue.Queue[str] = queue.Queue()

    def reader() -> None:
        assert process.stdout is not None
        for raw in iter(process.stdout.readline, ""):
            if raw.strip():
                collected.put(raw.strip())

    thread = threading.Thread(target=reader, daemon=True)
    thread.start()
    deadline = time.time() + 10
    while time.time() < deadline and len(lines) < 2:
        try:
            lines.append(collected.get(timeout=0.2))
        except queue.Empty:
            pass
    process.kill()
    thread.join(timeout=2)
    assert lines, "server produced no stdout lines"
    for line in lines:
        parsed = json.loads(line)
        assert parsed.get("jsonrpc") == "2.0"


def test_path_traversal_and_symlink_rejected(tmp_path: Path) -> None:
    base = tmp_path / "base"
    base.mkdir()
    with pytest.raises(ConfigError):
        resolve_safe(base, "../escape.txt")
    outside = tmp_path / "outside"
    outside.mkdir()
    link = base / "link"
    junction_ok = True
    if sys.platform == "win32":
        result = subprocess.run(
            ["cmd", "/c", "mklink", "/J", str(link), str(outside)],
            capture_output=True,
            text=True,
        )
        junction_ok = result.returncode == 0 and link.exists()
    else:
        try:
            link.symlink_to(outside, target_is_directory=True)
        except OSError:
            junction_ok = False
    if junction_ok:
        with pytest.raises(ConfigError):
            resolve_safe(base, "link/file.txt")
    with pytest.raises(ConfigError):
        resolve_safe(base, "CON.txt")


def test_managed_block_escape_preserves_user_text(tmp_path: Path) -> None:
    text = "# project\nuser text before\n"
    updated = upsert_managed_block(text, "codex", "AES content here")
    block, remainder = extract_managed_block(updated, "codex")
    assert block is not None
    assert "user text before" in remainder
    # Second upsert is idempotent (one block).
    again = upsert_managed_block(updated, "codex", "AES content here")
    blocks = [line for line in again.splitlines() if "AES-MANAGED-BEGIN" in line]
    assert len(blocks) == 1


def test_redaction_applies_before_storage() -> None:
    redactor = RedactionPolicy()
    payload = {"headers": {"authorization": "Bearer sk-abcdefghijklmnopqrstuvwxyz123456"}}
    redacted = redactor.redact(payload)
    assert "sk-abcdefghijklmnopqrstuvwxyz123456" not in str(redacted)
    assert "[REDACTED]" in str(redacted)


def test_rate_limiter_enforces_window() -> None:
    limiter = RateLimiter(window_seconds=60.0, max_calls=3)

    async def run() -> None:
        for _ in range(3):
            assert await limiter.acquire("t") is True
        assert await limiter.acquire("t") is False

    asyncio.run(run())


def test_http_middleware_enforces_host_origin_and_token() -> None:
    app = HttpSecurityMiddleware(
        _HealthApp(),
        token="secret-token",
        max_body_bytes=100,
    )

    async def run() -> None:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://127.0.0.1:8765") as client:
            # Health endpoint is public.
            response = await client.get("/health")
            assert response.status_code == 200
            # Token required for other endpoints.
            response = await client.get("/")
            assert response.status_code == 401
            response = await client.get(
                "/", headers={"Authorization": "Bearer secret-token"}
            )
            assert response.status_code == 200
            # Forged host rejected.
            response = await client.get(
                "/",
                headers={
                    "Authorization": "Bearer secret-token",
                    "Host": "evil.example.com",
                },
            )
            assert response.status_code == 403
            # Cross-origin browser request rejected.
            response = await client.get(
                "/",
                headers={
                    "Authorization": "Bearer secret-token",
                    "Origin": "https://evil.example.com",
                },
            )
            assert response.status_code == 403
            # Oversized body rejected.
            response = await client.post(
                "/",
                headers={"Authorization": "Bearer secret-token"},
                content="x" * 101,
            )
            assert response.status_code == 413

    asyncio.run(run())


def test_cli_refuses_public_bind(tmp_path: Path, monkeypatch) -> None:
    home = tmp_path / "aes-home"
    home.mkdir()
    build_mcp_harness(tmp_path, home=home, build_skills=False)
    monkeypatch.setenv("AES_HOME", str(home))
    runner = CliRunner()
    from aes_cli.cli import app

    result = runner.invoke(
        app,
        ["mcp", "serve", "--transport", "http", "--host", "0.0.0.0"],
    )
    assert result.exit_code == 2
    assert "refusing to bind" in result.output


class _HealthApp:
    async def __call__(self, scope, receive, send):
        await send(
            {
                "type": "http.response.start",
                "status": 200,
                "headers": [(b"content-type", b"application/json")],
            }
        )
        await send({"type": "http.response.body", "body": b'{"ok":true}'})
