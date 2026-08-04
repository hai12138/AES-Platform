"""Minimal HTTP client used by the AES Lab experience task."""

from __future__ import annotations

import httpx


def get_status(url: str) -> int:
    """Fetch a URL and return its HTTP status code.

    Intentional improvement point: this request does not yet set an explicit
    timeout. The experience task asks for explicit connect and read timeouts.
    """
    response = httpx.get(url)
    response.raise_for_status()
    return response.status_code
