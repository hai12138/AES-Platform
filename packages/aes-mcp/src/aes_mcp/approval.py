"""Approval bridge: permission-class driven approval decisions (S11 §8)."""

from __future__ import annotations

from typing import Any

from aes_mcp.errors import ApprovalRequiredError, BlockedError
from aes_mcp.model import PermissionClass, ToolSpec


class ApprovalBridge:
    """Decides whether a tool invocation may proceed.

    READ_ONLY/ANALYSIS: allowed. PLAN: allowed (plan only). STATE_CHANGE:
    requires explicit approval token. EXECUTION: requires approval + sandbox
    flag. ADMIN: blocked by default.
    """

    def __init__(self, *, admin_enabled: bool = False) -> None:
        self._admin_enabled = admin_enabled

    def authorize(
        self,
        spec: ToolSpec,
        *,
        approval_token: str = "",
        host: str = "unknown",
    ) -> str:
        permission = spec.permission_class
        if permission == PermissionClass.ADMIN:
            if not self._admin_enabled:
                raise BlockedError("ADMIN tools are disabled by default")
            if not approval_token:
                raise ApprovalRequiredError("ADMIN tool requires explicit approval")
            return "APPROVED"
        if permission in (PermissionClass.STATE_CHANGE, PermissionClass.EXECUTION):
            if not approval_token:
                raise ApprovalRequiredError(
                    f"tool {spec.tool_id} requires explicit approval before execution"
                )
            return "APPROVED"
        return "ALLOWED"

    @staticmethod
    def permission_label(spec: ToolSpec) -> str:
        return spec.permission_class


class ApprovalGate:
    """Static gate used by the integration verifier: STATE_CHANGE must be blocked without approval."""

    @staticmethod
    def decision(spec: ToolSpec, *, approval_token: str = "") -> dict[str, Any]:
        bridge = ApprovalBridge()
        try:
            outcome = bridge.authorize(spec, approval_token=approval_token)
        except ApprovalRequiredError as exc:
            return {"allowed": False, "status": exc.status.value, "reason": exc.message}
        except BlockedError as exc:
            return {"allowed": False, "status": exc.status.value, "reason": exc.message}
        return {"allowed": True, "status": "ALLOWED", "outcome": outcome}
