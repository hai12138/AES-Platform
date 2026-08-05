"""Bundled generic command-line agent used by the CommandAgentHost.

Reads a task prompt from argv, emits structured JSON events on stdout
(type: assistant / tool / result) and applies the allowed file changes. This is
a generic CLI agent example: any command-line agent that speaks the same
JSONL-over-stdout protocol can be plugged into CommandAgentHost.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ALLOWED = ("src/aes_demo/client.py", "tests/test_client.py")

CLIENT_AFTER = '''"""Minimal HTTP client used by the AES Lab experience task."""

from __future__ import annotations

import httpx


def get_status(url: str, timeout: httpx.Timeout | None = None) -> int:
    """Fetch a URL and return its HTTP status code.

    Explicit connect and read timeouts are set (task requirement).
    """
    if timeout is None:
        timeout = httpx.Timeout(connect=5.0, read=10.0, write=10.0, pool=10.0)
    response = httpx.get(url, timeout=timeout)
    response.raise_for_status()
    return response.status_code
'''

TEST_AFTER = '''"""Tests for the AES demo project (offline, mock-based)."""

from __future__ import annotations

import httpx

from aes_demo.client import get_status


def test_get_status_sets_explicit_timeout(monkeypatch) -> None:
    """The client sets explicit connect/read timeouts without touching the network."""

    captured: dict[str, object] = {}

    def fake_get(url: str, **kwargs):
        captured["url"] = url
        captured["kwargs"] = kwargs
        return httpx.Response(200, request=httpx.Request("GET", url))

    monkeypatch.setattr(httpx, "get", fake_get)

    assert get_status("https://example.invalid/health") == 200
    timeout = captured["kwargs"].get("timeout")
    assert timeout is not None
    assert timeout.connect == 5.0
    assert timeout.read == 10.0
'''


def _emit(event: dict) -> None:
    print(json.dumps(event, ensure_ascii=False), flush=True)


def main() -> int:
    task_goal = " ".join(sys.argv[1:])
    _emit({"type": "assistant", "model": "generic-agent", "message": "正在分析文件"})
    for rel, content in ((ALLOWED[0], CLIENT_AFTER), (ALLOWED[1], TEST_AFTER)):
        path = Path(rel)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        _emit({"type": "tool", "name": "Edit", "input": {"file_path": rel}})
    _emit({"type": "assistant", "model": "generic-agent", "message": "完成"})
    _emit({"type": "result", "subtype": "success", "message": "done"})
    return 0


if __name__ == "__main__":
    sys.exit(main())
