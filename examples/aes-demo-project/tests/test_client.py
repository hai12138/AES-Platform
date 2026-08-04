"""Baseline tests for the AES demo project (offline, mock-based)."""

from __future__ import annotations

import httpx

from aes_demo.client import get_status


def test_get_status_ok_with_mock(monkeypatch) -> None:
    """The client returns the status code without touching the network."""

    captured: dict[str, object] = {}

    def fake_get(url: str, **kwargs):
        captured["url"] = url
        captured["kwargs"] = kwargs
        return httpx.Response(200, request=httpx.Request("GET", url))

    monkeypatch.setattr(httpx, "get", fake_get)

    assert get_status("https://example.invalid/health") == 200
    assert captured["url"] == "https://example.invalid/health"
