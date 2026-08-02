"""Protocol compatibility layer: dual-era negotiation and capability gating (S11 §4)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from aes_mcp.version import (
    LATEST_PROTOCOL_VERSION,
    LEGACY_PROTOCOL_VERSION,
    PROTOCOL_COMPATIBILITY,
    PROTOCOL_VERSIONS,
)


@dataclass
class NegotiationRecord:
    requested: str = ""
    negotiated: str = ""
    supported: tuple[str, ...] = PROTOCOL_VERSIONS
    capabilities: dict[str, str] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "requested": self.requested,
            "negotiated": self.negotiated,
            "supported": list(self.supported),
            "capabilities": self.capabilities,
            "tasks_status": self.capabilities.get("tasks", "UNSUPPORTED_BY_SDK"),
        }


class ProtocolCompatibilityLayer:
    """Tracks negotiated protocol version and gates feature advertising.

    The underlying MCP SDK performs the actual dual-era handshake
    (2025-11-25 and 2026-07-28). This layer records the negotiated version,
    exposes the capability matrix and rejects unsupported versions explicitly.
    """

    def __init__(self) -> None:
        self._negotiation = NegotiationRecord()

    def supported_versions(self) -> list[str]:
        return list(PROTOCOL_VERSIONS)

    def negotiate(self, requested: str) -> str:
        if requested in PROTOCOL_VERSIONS:
            self._negotiation.requested = requested
            self._negotiation.negotiated = requested
        elif requested:
            # Unknown version: fall back to the newest supported for the record,
            # the SDK rejects with UnsupportedProtocolVersionErrorData.
            self._negotiation.requested = requested
            self._negotiation.negotiated = LATEST_PROTOCOL_VERSION
        else:
            self._negotiation.negotiated = LATEST_PROTOCOL_VERSION
        self._negotiation.capabilities = self.capability_matrix(
            self._negotiation.negotiated
        )
        return self._negotiation.negotiated

    def capability_matrix(self, protocol_version: str = "") -> dict[str, str]:
        version = protocol_version or self._negotiation.negotiated or LATEST_PROTOCOL_VERSION
        return {
            feature: states.get(version, "UNSUPPORTED")
            for feature, states in PROTOCOL_COMPATIBILITY.items()
        }

    def feature_supported(self, feature: str, protocol_version: str = "") -> bool:
        return (
            self.capability_matrix(protocol_version).get(feature, "UNSUPPORTED")
            == "SUPPORTED"
        )

    def record(self) -> NegotiationRecord:
        return self._negotiation

    def diagnostics(self) -> dict[str, Any]:
        return {
            "protocol": self._negotiation.to_dict(),
            "legacy_deprecations": [
                {
                    "feature": "session_id_as_state",
                    "status": "DEPRECATED",
                    "note": "cross-call state uses explicit Operation Handles",
                }
            ],
            "sdk_tasks_class_present": False,
        }
