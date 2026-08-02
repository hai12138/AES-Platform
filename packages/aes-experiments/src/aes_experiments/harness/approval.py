"""Scoped approval enforcement (S5)."""

from __future__ import annotations

from datetime import datetime

from aes_experiments.errors import ApprovalRequiredError
from aes_experiments.model import ApprovalDecision, ApprovalRecord, ExperimentManifest


class ApprovalProvider:
    def ensure(
        self,
        manifest: ExperimentManifest,
        approvals: list[ApprovalRecord],
        operation: str,
        scope: str,
    ) -> None:
        now = datetime.now().astimezone().replace(tzinfo=None)
        for approval in approvals:
            if approval.operation.value != operation:
                continue
            if approval.manifest_version != manifest.version:
                continue
            if approval.decision is not ApprovalDecision.APPROVED:
                continue
            if approval.expires_at is not None and now > approval.expires_at:
                continue
            if scope and approval.scope and scope not in approval.scope and approval.scope not in scope:
                continue
            return
        raise ApprovalRequiredError(
            f"experiment {manifest.experiment_id} requires approval for {operation}"
            f" (manifest v{manifest.version}, scope {scope or 'default'})",
            details={
                "experiment_id": manifest.experiment_id,
                "operation": operation,
                "manifest_version": manifest.version,
                "scope": scope,
            },
        )


class ScopedApprovalProvider(ApprovalProvider):
    """ApprovalProvider that also validates operation-scope pairs upfront."""

    def __init__(self, *, allow_shell: bool = False) -> None:
        self.allow_shell = allow_shell

    def ensure(
        self,
        manifest: ExperimentManifest,
        approvals: list[ApprovalRecord],
        operation: str,
        scope: str,
    ) -> None:
        if operation == "SHELL_RUNNER" and not self.allow_shell:
            raise ApprovalRequiredError(
                "shell runner is disabled by default; explicit SHELL_RUNNER approval is required",
                details={"experiment_id": manifest.experiment_id},
            )
        super().ensure(manifest, approvals, operation, scope)
