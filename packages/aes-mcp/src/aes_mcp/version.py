"""Version and protocol constants for the AES MCP server (S11)."""

from __future__ import annotations

import importlib.metadata

MCP_SERVER_VERSION = "0.1.0"

try:
    SDK_VERSION = importlib.metadata.version("mcp")
except Exception:  # pragma: no cover - fallback for raw checkout
    SDK_VERSION = "0.0.0"

# Protocol versions formally supported by the server (frozen contract).
LATEST_PROTOCOL_VERSION = "2026-07-28"
LEGACY_PROTOCOL_VERSION = "2025-11-25"
PROTOCOL_VERSIONS = (LATEST_PROTOCOL_VERSION, LEGACY_PROTOCOL_VERSION)

# Compatibility matrix: feature -> per-protocol availability.
PROTOCOL_COMPATIBILITY = {
    "tools": {LATEST_PROTOCOL_VERSION: "SUPPORTED", LEGACY_PROTOCOL_VERSION: "SUPPORTED"},
    "resources": {LATEST_PROTOCOL_VERSION: "SUPPORTED", LEGACY_PROTOCOL_VERSION: "SUPPORTED"},
    "prompts": {LATEST_PROTOCOL_VERSION: "SUPPORTED", LEGACY_PROTOCOL_VERSION: "SUPPORTED"},
    "templates": {LATEST_PROTOCOL_VERSION: "SUPPORTED", LEGACY_PROTOCOL_VERSION: "SUPPORTED"},
    "subscriptions": {LATEST_PROTOCOL_VERSION: "SUPPORTED", LEGACY_PROTOCOL_VERSION: "SUPPORTED"},
    "tasks": {LATEST_PROTOCOL_VERSION: "UNSUPPORTED_BY_SDK", LEGACY_PROTOCOL_VERSION: "UNSUPPORTED_BY_SDK"},
    "elicitation": {LATEST_PROTOCOL_VERSION: "UNSUPPORTED_BY_SDK", LEGACY_PROTOCOL_VERSION: "UNSUPPORTED_BY_SDK"},
    "apps": {LATEST_PROTOCOL_VERSION: "UNSUPPORTED_BY_SDK", LEGACY_PROTOCOL_VERSION: "UNSUPPORTED_BY_SDK"},
}
