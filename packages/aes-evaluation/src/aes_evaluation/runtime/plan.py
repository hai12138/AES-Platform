"""Execution planning and scoped approvals."""

from __future__ import annotations

from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from aes_evaluation.errors import approval_required
from aes_evaluation.model.enums import ExecutionMode
from aes_evaluation.model.types import ExecutionPlan
from aes_evaluation.runtime.sandbox import SandboxPolicy
from aes_evaluation.util import project_fingerprint, stable_hash


def _utcnow() -> datetime:
    return datetime.now().astimezone().replace(tzinfo=None)


class ExecutionPlanner:
    """Builds an execution plan with explicit permissions and cleanup."""

    def plan(
        self,
        *,
        project_root: Path,
        project_id: str,
        dataset_id: str,
        dataset_version: str,
        runtime_config_version: str,
        adapter_id: str,
        commands: list[list[str]],
        policy: SandboxPolicy,
    ) -> ExecutionPlan:
        fingerprint = project_fingerprint(project_root)
        plan_id = "PLAN-" + stable_hash(
            project_id, fingerprint, dataset_id, dataset_version,
            runtime_config_version, adapter_id, length=16,
        ).upper()
        return ExecutionPlan(
            plan_id=plan_id,
            project_id=project_id,
            project_fingerprint=fingerprint,
            dataset_id=dataset_id,
            dataset_version=dataset_version,
            runtime_config_version=runtime_config_version,
            execution_mode=policy.execution_mode,
            adapter_id=adapter_id,
            commands=commands,
            working_directory=str(project_root.resolve()),
            environment_variables=list(policy.env_whitelist),
            network_policy=policy.network,
            filesystem_policy=policy.filesystem,
            ports=[],
            models=[],
            credentials=[],
            resource_limits={
                "max_memory_mb": policy.max_memory_mb,
                "max_processes": policy.max_processes,
                "max_output_bytes": policy.max_output_bytes,
            },
            timeout_seconds=policy.timeout_seconds,
            cleanup_plan=["terminate process tree", "remove temp workspace files"],
        )


class ApprovalService:
    """Scoped, expiring approvals bound to project fingerprint + versions."""

    def __init__(self, repository: Any, *, default_ttl_hours: int = 24) -> None:
        self.repository = repository
        self.default_ttl_hours = default_ttl_hours

    def request(
        self,
        *,
        plan: ExecutionPlan,
        operation: str,
        scope: list[str],
        requested_by: str = "cli",
    ) -> dict[str, Any]:
        approval_id = "APR-" + stable_hash(
            plan.plan_id, operation, _utcnow().isoformat(), length=16,
        ).upper()
        record = {
            "approval_id": approval_id,
            "plan_id": plan.plan_id,
            "project_id": plan.project_id,
            "project_fingerprint": plan.project_fingerprint,
            "dataset_id": plan.dataset_id,
            "dataset_version": plan.dataset_version,
            "runtime_config_version": plan.runtime_config_version,
            "operation": operation,
            "scope": scope,
            "status": "PENDING",
            "requested_by": requested_by,
            "requested_at": _utcnow().isoformat(),
            "approved_at": None,
            "expires_at": (_utcnow() + timedelta(hours=self.default_ttl_hours)).isoformat(),
            "decision": "",
            "reason": "",
        }
        self.repository.save_approval(record)
        return record

    def approve(
        self,
        approval_id: str,
        *,
        approver: str = "cli",
        reason: str,
    ) -> dict[str, Any]:
        record = self.repository.get_approval(approval_id)
        if record is None:
            raise approval_required(f"unknown approval {approval_id}")
        record["status"] = "APPROVED"
        record["approved_at"] = _utcnow().isoformat()
        record["decision"] = "APPROVE"
        record["reason"] = reason
        record["approved_by"] = approver
        self.repository.update_approval(record)
        return record

    def reject(self, approval_id: str, *, reason: str) -> dict[str, Any]:
        record = self.repository.get_approval(approval_id)
        if record is None:
            raise approval_required(f"unknown approval {approval_id}")
        record["status"] = "REJECTED"
        record["decision"] = "REJECT"
        record["reason"] = reason
        self.repository.update_approval(record)
        return record

    def is_valid(
        self,
        approval_id: str,
        *,
        plan: ExecutionPlan,
        now: datetime | None = None,
    ) -> bool:
        record = self.repository.get_approval(approval_id)
        if record is None:
            return False
        if record["status"] != "APPROVED":
            return False
        if record["project_fingerprint"] != plan.project_fingerprint:
            return False
        if record["dataset_version"] != plan.dataset_version:
            return False
        if record["runtime_config_version"] != plan.runtime_config_version:
            return False
        expires_at = datetime.fromisoformat(record["expires_at"])
        if (now or _utcnow()) > expires_at:
            return False
        return True
