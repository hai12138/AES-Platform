"""Persistence for the S13 E3 generic domain (created by 0015)."""

from __future__ import annotations

import json
from datetime import datetime
from typing import Any

from sqlalchemy import delete, func, select

from aes_api.storage.e3_models import (
    AgentHostConfigurationModel,
    AgentHostModel,
    ExecutionProfileModel,
    ModelProviderConfigurationModel,
    ModelProviderModel,
    ProviderConnectionModel,
    ProviderProfileModel,
    TaskArtifactModel,
    TaskDecisionModel,
    TaskEventModel,
    TaskModel,
    TaskPlanModel,
    TaskReviewModel,
    TaskRunModel,
    TaskTestResultModel,
)
from aes_storage.engine import StorageHandle


def _now() -> datetime:
    return datetime.now().astimezone().replace(tzinfo=None)


def _dumps(data: Any) -> str:
    return json.dumps(data, ensure_ascii=False, sort_keys=True, default=str)


def _loads(value: str | None, default: Any) -> Any:
    if not value:
        return default
    try:
        return json.loads(value)
    except json.JSONDecodeError:
        return default


class E3Repository:
    def __init__(self, handle: StorageHandle) -> None:
        self.handle = handle

    # ---------------------------------------------------------- registries

    def upsert_agent_host(self, host: dict[str, Any]) -> None:
        with self.handle.session() as session:
            row = session.get(AgentHostModel, host["host_type"])
            if row is None:
                session.add(
                    AgentHostModel(
                        id=host["host_type"],
                        host_type=host["host_type"],
                        adapter_version=host.get("adapter_version", ""),
                        display_name=host.get("display_name", ""),
                        enabled=host.get("enabled", True),
                        payload=_dumps(host.get("payload", {})),
                    )
                )
            else:
                row.adapter_version = host.get("adapter_version", row.adapter_version)
                row.display_name = host.get("display_name", row.display_name)
                row.enabled = host.get("enabled", row.enabled)
                row.payload = _dumps(host.get("payload", row.payload))

    def list_agent_hosts(self) -> list[dict[str, Any]]:
        with self.handle.session() as session:
            rows = session.scalars(select(AgentHostModel).order_by(AgentHostModel.host_type)).all()
            return [
                {
                    "host_type": row.host_type,
                    "adapter_version": row.adapter_version,
                    "display_name": row.display_name,
                    "enabled": row.enabled,
                }
                for row in rows
            ]

    def upsert_model_provider(self, provider: dict[str, Any]) -> None:
        with self.handle.session() as session:
            row = session.get(ModelProviderModel, provider["provider_type"])
            if row is None:
                session.add(
                    ModelProviderModel(
                        id=provider["provider_type"],
                        provider_type=provider["provider_type"],
                        adapter_version=provider.get("adapter_version", ""),
                        display_name=provider.get("display_name", ""),
                        enabled=provider.get("enabled", True),
                        payload=_dumps(provider.get("payload", {})),
                    )
                )
            else:
                row.display_name = provider.get("display_name", row.display_name)
                row.enabled = provider.get("enabled", row.enabled)

    def list_model_providers(self) -> list[dict[str, Any]]:
        with self.handle.session() as session:
            rows = session.scalars(select(ModelProviderModel).order_by(ModelProviderModel.provider_type)).all()
            return [
                {
                    "provider_type": row.provider_type,
                    "adapter_version": row.adapter_version,
                    "display_name": row.display_name,
                    "enabled": row.enabled,
                }
                for row in rows
            ]

    def upsert_provider_profile(self, profile: dict[str, Any]) -> None:
        with self.handle.session() as session:
            row = session.get(ProviderProfileModel, profile["profile_id"])
            if row is None:
                session.add(
                    ProviderProfileModel(
                        id=profile["profile_id"],
                        profile_id=profile["profile_id"],
                        adapter_type=profile["adapter_type"],
                        display_name=profile.get("display_name", ""),
                        default_base_url=profile.get("default_base_url", ""),
                        supported_models=_dumps(profile.get("supported_models", [])),
                        payload=_dumps(profile.get("payload", {})),
                    )
                )
            else:
                row.adapter_type = profile["adapter_type"]
                row.display_name = profile.get("display_name", row.display_name)

    def list_provider_profiles(self) -> list[dict[str, Any]]:
        with self.handle.session() as session:
            rows = session.scalars(select(ProviderProfileModel).order_by(ProviderProfileModel.profile_id)).all()
            return [
                {
                    "profile_id": row.profile_id,
                    "adapter_type": row.adapter_type,
                    "display_name": row.display_name,
                    "default_base_url": row.default_base_url,
                    "supported_models": _loads(row.supported_models, []),
                }
                for row in rows
            ]

    # ------------------------------------------------------------ host config

    def upsert_host_config(self, config: dict[str, Any]) -> None:
        with self.handle.session() as session:
            existing = session.scalar(
                select(AgentHostConfigurationModel).where(
                    AgentHostConfigurationModel.host_type == config["host_type"]
                )
            )
            if existing is None:
                session.add(
                    AgentHostConfigurationModel(
                        id=f"ah-{config['host_type']}",
                        host_type=config["host_type"],
                        configuration_ref=config.get("configuration_ref", ""),
                        status=config.get("status", "UNCONFIGURED"),
                        capabilities_snapshot=_dumps(config.get("capabilities_snapshot", {})),
                        payload=_dumps(config.get("payload", {})),
                    )
                )
            else:
                existing.configuration_ref = config.get("configuration_ref", existing.configuration_ref)
                existing.status = config.get("status", existing.status)
                existing.capabilities_snapshot = _dumps(config.get("capabilities_snapshot", existing.capabilities_snapshot))
                existing.payload = _dumps(config.get("payload", existing.payload))

    def get_host_config(self, host_type: str) -> dict[str, Any] | None:
        with self.handle.session() as session:
            row = session.scalar(
                select(AgentHostConfigurationModel).where(
                    AgentHostConfigurationModel.host_type == host_type
                )
            )
            if row is None:
                return None
            return {
                "host_type": row.host_type,
                "configuration_ref": row.configuration_ref,
                "status": row.status,
                "capabilities_snapshot": _loads(row.capabilities_snapshot, {}),
                "payload": _loads(row.payload, {}),
            }

    def delete_host_config(self, host_type: str) -> None:
        with self.handle.session() as session:
            session.execute(
                delete(AgentHostConfigurationModel).where(
                    AgentHostConfigurationModel.host_type == host_type
                )
            )

    # ----------------------------------------------------------- provider config

    def upsert_provider_config(self, config: dict[str, Any]) -> None:
        with self.handle.session() as session:
            existing = session.scalar(
                select(ModelProviderConfigurationModel).where(
                    ModelProviderConfigurationModel.provider_type == config["provider_type"]
                )
            )
            if existing is None:
                session.add(
                    ModelProviderConfigurationModel(
                        id=f"mc-{config['provider_type']}",
                        provider_type=config["provider_type"],
                        profile_id=config.get("profile_id", ""),
                        base_url=config.get("base_url", ""),
                        model=config.get("model", ""),
                        secret_ref=config.get("secret_ref", ""),
                        request_timeout=config.get("request_timeout", 30),
                        status=config.get("status", "UNCONFIGURED"),
                        payload=_dumps(config.get("payload", {})),
                    )
                )
            else:
                existing.profile_id = config.get("profile_id", existing.profile_id)
                existing.base_url = config.get("base_url", existing.base_url)
                existing.model = config.get("model", existing.model)
                existing.secret_ref = config.get("secret_ref", existing.secret_ref)
                existing.request_timeout = config.get("request_timeout", existing.request_timeout)
                existing.status = config.get("status", existing.status)

    def get_provider_config(self, provider_type: str) -> dict[str, Any] | None:
        with self.handle.session() as session:
            row = session.scalar(
                select(ModelProviderConfigurationModel).where(
                    ModelProviderConfigurationModel.provider_type == provider_type
                )
            )
            if row is None:
                return None
            return {
                "provider_type": row.provider_type,
                "profile_id": row.profile_id,
                "base_url": row.base_url,
                "model": row.model,
                "secret_ref": row.secret_ref,
                "request_timeout": row.request_timeout,
                "status": row.status,
                "payload": _loads(row.payload, {}),
            }

    def list_provider_configs(self) -> list[dict[str, Any]]:
        with self.handle.session() as session:
            rows = session.scalars(select(ModelProviderConfigurationModel)).all()
            return [
                {
                    "provider_type": row.provider_type,
                    "profile_id": row.profile_id,
                    "base_url": row.base_url,
                    "model": row.model,
                    "secret_ref": row.secret_ref,
                    "status": row.status,
                }
                for row in rows
            ]

    def delete_provider_config(self, provider_type: str) -> None:
        with self.handle.session() as session:
            session.execute(
                delete(ModelProviderConfigurationModel).where(
                    ModelProviderConfigurationModel.provider_type == provider_type
                )
            )

    # --------------------------------------------------- provider connections

    def save_provider_connection(self, connection: dict[str, Any]) -> None:
        now = _now()
        with self.handle.session() as session:
            existing = session.get(ProviderConnectionModel, connection["connection_id"])
            if existing is None:
                session.add(
                    ProviderConnectionModel(
                        id=connection["connection_id"],
                        connection_id=connection["connection_id"],
                        name=connection.get("name", ""),
                        provider_type=connection.get("provider_type", "openai-compatible"),
                        profile_id=connection.get("profile_id", ""),
                        base_url=connection.get("base_url", ""),
                        model=connection.get("model", ""),
                        secret_ref=connection.get("secret_ref", ""),
                        request_timeout=connection.get("request_timeout", 30),
                        status=connection.get("status", "UNCONFIGURED"),
                        enabled=connection.get("enabled", True),
                        is_default=connection.get("is_default", False),
                        purpose=connection.get("purpose", "any"),
                        allow_untested=connection.get("allow_untested", False),
                        last_test_result=_dumps(connection.get("last_test_result", {})),
                        created_at=connection.get("created_at", now),
                        updated_at=now,
                        payload=_dumps(connection.get("payload", {})),
                    )
                )
            else:
                for key in ("name", "provider_type", "profile_id", "base_url", "model",
                            "secret_ref", "request_timeout", "status", "enabled",
                            "is_default", "purpose", "allow_untested"):
                    if key in connection:
                        setattr(existing, key, connection[key])
                existing.updated_at = now
                if "last_test_result" in connection:
                    existing.last_test_result = _dumps(connection["last_test_result"])
                if "payload" in connection:
                    existing.payload = _dumps(connection.get("payload", {}))

    def get_provider_connection(self, connection_id: str) -> dict[str, Any] | None:
        with self.handle.session() as session:
            row = session.get(ProviderConnectionModel, connection_id)
            if row is None:
                return None
            return {
                "connection_id": row.connection_id,
                "name": row.name,
                "provider_type": row.provider_type,
                "profile_id": row.profile_id,
                "base_url": row.base_url,
                "model": row.model,
                "secret_ref": row.secret_ref,
                "request_timeout": row.request_timeout,
                "status": row.status,
                "enabled": row.enabled,
                "is_default": row.is_default,
                "purpose": row.purpose,
                "allow_untested": row.allow_untested,
                "last_test_result": _loads(row.last_test_result, {}),
                "created_at": row.created_at,
                "updated_at": row.updated_at,
                "payload": _loads(row.payload, {}),
            }

    def list_provider_connections(self) -> list[dict[str, Any]]:
        with self.handle.session() as session:
            rows = session.scalars(
                select(ProviderConnectionModel).order_by(ProviderConnectionModel.name)
            ).all()
            return [
                {
                    "connection_id": row.connection_id,
                    "name": row.name,
                    "provider_type": row.provider_type,
                    "profile_id": row.profile_id,
                    "base_url": row.base_url,
                    "model": row.model,
                    "secret_ref": row.secret_ref,
                    "request_timeout": row.request_timeout,
                    "status": row.status,
                    "enabled": row.enabled,
                    "is_default": row.is_default,
                    "purpose": row.purpose,
                    "allow_untested": row.allow_untested,
                    "last_test_result": _loads(row.last_test_result, {}),
                    "updated_at": row.updated_at,
                }
                for row in rows
            ]

    def delete_provider_connection(self, connection_id: str) -> None:
        with self.handle.session() as session:
            session.execute(
                delete(ProviderConnectionModel).where(
                    ProviderConnectionModel.connection_id == connection_id
                )
            )

    # ------------------------------------------------------ execution profiles

    def save_execution_profile(self, profile: dict[str, Any]) -> None:
        with self.handle.session() as session:
            existing = session.get(ExecutionProfileModel, profile["profile_id"])
            if existing is not None:
                return
            session.add(
                ExecutionProfileModel(
                    id=profile["profile_id"],
                    profile_id=profile["profile_id"],
                    name=profile["name"],
                    host_type=profile["host_type"],
                    provider_type=profile.get("provider_type", ""),
                    provider_profile=profile.get("provider_profile", ""),
                    provider_connection_id=profile.get("provider_connection_id", ""),
                    model=profile.get("model", ""),
                    provider_control_mode=profile.get("provider_control_mode", "HOST_MANAGED"),
                    max_model_requests=profile.get("max_model_requests", 20),
                    allow_paid_overage=profile.get("allow_paid_overage", False),
                    enabled=profile.get("enabled", True),
                    version=profile.get("version", 1),
                    updated_at=profile.get("updated_at") or _now(),
                    policy=_dumps(profile.get("policy", {})),
                    created_at=_now(),
                )
            )

    def update_execution_profile(self, profile_id: str, updates: dict[str, Any]) -> dict[str, Any] | None:
        """Apply an edit and bump the version (0020). Returns the updated row."""
        with self.handle.session() as session:
            row = session.get(ExecutionProfileModel, profile_id)
            if row is None:
                return None
            for key in ("name", "host_type", "provider_type", "provider_profile",
                        "provider_connection_id", "model", "provider_control_mode",
                        "max_model_requests", "allow_paid_overage", "enabled", "policy"):
                if key in updates:
                    setattr(row, key, updates[key])
            row.version = int(getattr(row, "version", 1) or 1) + 1
            row.updated_at = _now()
            # Build the return dict from the row INSIDE the same session (a
            # separate session would read the pre-commit state).
            return {
                "profile_id": row.profile_id,
                "name": row.name,
                "host_type": row.host_type,
                "provider_type": row.provider_type,
                "provider_profile": row.provider_profile,
                "provider_connection_id": row.provider_connection_id,
                "model": row.model,
                "provider_control_mode": row.provider_control_mode,
                "max_model_requests": row.max_model_requests,
                "allow_paid_overage": row.allow_paid_overage,
                "enabled": row.enabled,
                "version": row.version,
                "updated_at": row.updated_at,
                "policy": _loads(row.policy, {}),
            }

    def get_execution_profile(self, profile_id: str) -> dict[str, Any] | None:
        with self.handle.session() as session:
            row = session.get(ExecutionProfileModel, profile_id)
            if row is None:
                return None
            return {
                "profile_id": row.profile_id,
                "name": row.name,
                "host_type": row.host_type,
                "provider_type": row.provider_type,
                "provider_profile": row.provider_profile,
                "provider_connection_id": row.provider_connection_id,
                "model": row.model,
                "provider_control_mode": row.provider_control_mode,
                "max_model_requests": row.max_model_requests,
                "allow_paid_overage": row.allow_paid_overage,
                "enabled": row.enabled,
                "version": row.version,
                "updated_at": row.updated_at,
                "policy": _loads(row.policy, {}),
            }

    def list_execution_profiles(self, provider_connection_id: str = "") -> list[dict[str, Any]]:
        with self.handle.session() as session:
            query = select(ExecutionProfileModel).order_by(ExecutionProfileModel.name)
            if provider_connection_id:
                query = query.where(
                    ExecutionProfileModel.provider_connection_id == provider_connection_id
                )
            rows = session.scalars(query).all()
            return [
                {
                    "profile_id": row.profile_id,
                    "name": row.name,
                    "host_type": row.host_type,
                    "provider_type": row.provider_type,
                    "provider_profile": row.provider_profile,
                    "provider_connection_id": row.provider_connection_id,
                    "model": row.model,
                    "provider_control_mode": row.provider_control_mode,
                    "max_model_requests": row.max_model_requests,
                    "allow_paid_overage": row.allow_paid_overage,
                    "enabled": row.enabled,
                    "version": row.version,
                    "updated_at": row.updated_at,
                }
                for row in rows
            ]

    def delete_execution_profile(self, profile_id: str) -> bool:
        with self.handle.session() as session:
            row = session.get(ExecutionProfileModel, profile_id)
            if row is None:
                return False
            session.delete(row)
            return True

    def list_tasks_using_profile(self, profile_id: str) -> list[dict[str, Any]]:
        """Tasks whose plan/run froze a snapshot of this profile (0020)."""
        with self.handle.session() as session:
            rows = session.scalars(
                select(TaskRunModel).where(TaskRunModel.profile_snapshot.like(f'%"{profile_id}"%'))
            ).all()
            task_ids = sorted({r.task_id for r in rows})
            return [
                {"task_id": tid, "profile_id": profile_id}
                for tid in task_ids
            ]

    # ---------------------------------------------------------------- tasks

    def create_task(self, task: dict[str, Any]) -> None:
        now = _now()
        with self.handle.session() as session:
            session.add(
                TaskModel(
                    id=task["task_id"], task_id=task["task_id"],
                    project_id=task["project_id"], title=task.get("title", ""),
                    goal=task.get("goal", ""), status=task.get("status", "DRAFT"),
                    files_allowed=_dumps(task.get("files_allowed", [])),
                    files_forbidden=_dumps(task.get("files_forbidden", [])),
                    test_command=task.get("test_command", ""),
                    acceptance_criteria=_dumps(task.get("acceptance_criteria", [])),
                    max_rounds=task.get("max_rounds", 3),
                    archived=task.get("archived", False),
                    voided=task.get("voided", False),
                    void_reason=task.get("void_reason", ""),
                    parent_task_id=task.get("parent_task_id", ""),
                    created_at=now, updated_at=now,
                )
            )

    def get_task(self, task_id: str) -> dict[str, Any] | None:
        with self.handle.session() as session:
            row = session.get(TaskModel, task_id)
            if row is None:
                return None
            return {
                "task_id": row.task_id, "project_id": row.project_id,
                "title": row.title, "goal": row.goal, "status": row.status,
                "files_allowed": _loads(row.files_allowed, []),
                "files_forbidden": _loads(row.files_forbidden, []),
                "test_command": row.test_command,
                "acceptance_criteria": _loads(row.acceptance_criteria, []),
                "max_rounds": row.max_rounds,
                "archived": row.archived, "voided": row.voided,
                "void_reason": row.void_reason, "parent_task_id": row.parent_task_id,
                "created_at": row.created_at, "updated_at": row.updated_at,
            }

    def update_task_fields(self, task_id: str, updates: dict[str, Any]) -> None:
        with self.handle.session() as session:
            row = session.get(TaskModel, task_id)
            if row is not None:
                for key in ("status", "archived", "voided", "void_reason", "parent_task_id"):
                    if key in updates:
                        setattr(row, key, updates[key])
                row.updated_at = _now()

    def list_tasks(self, project_id: str = "") -> list[dict[str, Any]]:
        with self.handle.session() as session:
            query = select(TaskModel).order_by(TaskModel.created_at.desc())
            if project_id:
                query = query.where(TaskModel.project_id == project_id)
            return [
                {"task_id": row.task_id, "project_id": row.project_id, "title": row.title,
                 "goal": row.goal, "status": row.status,
                 "files_allowed": _loads(row.files_allowed, []),
                 "files_forbidden": _loads(row.files_forbidden, []),
                 "test_command": row.test_command,
                 "acceptance_criteria": _loads(row.acceptance_criteria, []),
                 "max_rounds": row.max_rounds, "created_at": row.created_at}
                for row in session.scalars(query).all()
            ]

    def update_task_status(self, task_id: str, status: str) -> None:
        with self.handle.session() as session:
            row = session.get(TaskModel, task_id)
            if row is not None:
                row.status = status
                row.updated_at = _now()

    # ---------------------------------------------------------------- plans

    def save_plan(self, plan: dict[str, Any]) -> None:
        with self.handle.session() as session:
            if session.get(TaskPlanModel, plan["plan_id"]) is not None:
                return
            session.add(
                TaskPlanModel(
                    id=plan["plan_id"], plan_id=plan["plan_id"], task_id=plan["task_id"],
                    goal=plan.get("goal", ""), assumptions=_dumps(plan.get("assumptions", [])),
                    steps=_dumps(plan.get("steps", [])), files_allowed=_dumps(plan.get("files_allowed", [])),
                    files_forbidden=_dumps(plan.get("files_forbidden", [])), test_command=plan.get("test_command", ""),
                    risk_level=plan.get("risk_level", "MEDIUM"),
                    estimated_model_requests=plan.get("estimated_model_requests", 0),
                    rollback_strategy=plan.get("rollback_strategy", ""),
                    policy=_dumps(plan.get("policy", {})), status=plan.get("status", "DRAFT"),
                    approved_at=plan.get("approved_at"), approved_by=plan.get("approved_by", ""),
                )
            )

    def get_plan(self, plan_id: str) -> dict[str, Any] | None:
        with self.handle.session() as session:
            row = session.get(TaskPlanModel, plan_id)
            if row is None:
                return None
            return {
                "plan_id": row.plan_id, "task_id": row.task_id, "goal": row.goal,
                "assumptions": _loads(row.assumptions, []), "steps": _loads(row.steps, []),
                "files_allowed": _loads(row.files_allowed, []),
                "files_forbidden": _loads(row.files_forbidden, []),
                "test_command": row.test_command, "risk_level": row.risk_level,
                "estimated_model_requests": row.estimated_model_requests,
                "rollback_strategy": row.rollback_strategy, "policy": _loads(row.policy, {}),
                "status": row.status, "approved_at": row.approved_at, "approved_by": row.approved_by,
            }

    def approve_plan(self, plan_id: str, approved_by: str = "web") -> None:
        with self.handle.session() as session:
            row = session.get(TaskPlanModel, plan_id)
            if row is not None:
                row.status = "APPROVED"
                row.approved_at = _now()
                row.approved_by = approved_by

    # ----------------------------------------------------------------- runs

    def save_run(self, run: dict[str, Any]) -> None:
        with self.handle.session() as session:
            existing = session.get(TaskRunModel, run["run_id"])
            if existing is None:
                session.add(
                    TaskRunModel(
                        id=run["run_id"], run_id=run["run_id"], task_id=run["task_id"],
                        plan_id=run["plan_id"], status=run.get("status", "PLANNED"),
                        project_path=run.get("project_path", ""),
                        baseline_commit=run.get("baseline_commit", ""),
                        baseline_hashes=_dumps(run.get("baseline_hashes", {})),
                        host_type=run.get("host_type", ""), provider_type=run.get("provider_type", ""),
                        provider_profile=run.get("provider_profile", ""),
                        provider_control_mode=run.get("provider_control_mode", "HOST_MANAGED"),
                        requested_model=run.get("requested_model", ""),
                        reported_model=run.get("reported_model", ""),
                        model_request_count=run.get("model_request_count", 0),
                        policy_violation=_dumps(run.get("policy_violation", {})),
                        diff_summary=_dumps(run.get("diff_summary", {})),
                        profile_snapshot=_dumps(run.get("profile_snapshot", {})),
                        preflight=_dumps(run.get("preflight", [])),
                        cancelled_reason=run.get("cancelled_reason", ""),
                        cancelled_by=run.get("cancelled_by", ""),
                        voided=run.get("voided", False),
                        void_reason=run.get("void_reason", ""),
                        voided_by=run.get("voided_by", ""),
                        voided_at=run.get("voided_at"),
                        started_at=run.get("started_at"), completed_at=run.get("completed_at"),
                        payload=_dumps(run.get("payload", {})),
                    )
                )
            else:
                # Partial update: only provided fields change.
                for key in ("status", "baseline_commit", "reported_model", "model_request_count",
                            "started_at", "completed_at", "cancelled_reason", "cancelled_by",
                            "voided", "void_reason", "voided_by", "voided_at"):
                    if key in run:
                        setattr(existing, key, run[key])
                for json_key in ("baseline_hashes", "policy_violation", "diff_summary",
                                 "payload", "profile_snapshot", "preflight"):
                    if json_key in run:
                        setattr(existing, json_key, _dumps(run[json_key]))

    def get_run(self, run_id: str) -> dict[str, Any] | None:
        with self.handle.session() as session:
            row = session.get(TaskRunModel, run_id)
            if row is None:
                return None
            return {
                "run_id": row.run_id, "task_id": row.task_id, "plan_id": row.plan_id,
                "status": row.status, "project_path": row.project_path,
                "baseline_commit": row.baseline_commit,
                "baseline_hashes": _loads(row.baseline_hashes, {}),
                "host_type": row.host_type, "provider_type": row.provider_type,
                "provider_profile": row.provider_profile,
                "provider_control_mode": row.provider_control_mode,
                "requested_model": row.requested_model, "reported_model": row.reported_model,
                "model_request_count": row.model_request_count,
                "policy_violation": _loads(row.policy_violation, {}),
                "diff_summary": _loads(row.diff_summary, {}),
                "profile_snapshot": _loads(row.profile_snapshot, {}),
                "preflight": _loads(row.preflight, []),
                "cancelled_reason": row.cancelled_reason,
                "cancelled_by": row.cancelled_by,
                "voided": row.voided, "void_reason": row.void_reason,
                "voided_by": row.voided_by, "voided_at": row.voided_at,
                "started_at": row.started_at, "completed_at": row.completed_at,
                "payload": _loads(row.payload, {}),
            }

    def list_runs(self, task_id: str = "") -> list[dict[str, Any]]:
        with self.handle.session() as session:
            query = select(TaskRunModel).order_by(TaskRunModel.started_at.desc())
            if task_id:
                query = query.where(TaskRunModel.task_id == task_id)
            return [
                {"run_id": row.run_id, "task_id": row.task_id, "plan_id": row.plan_id,
                 "status": row.status, "model_request_count": row.model_request_count,
                 "started_at": row.started_at, "completed_at": row.completed_at,
                 "host_type": row.host_type}
                for row in session.scalars(query).all()
            ]

    # --------------------------------------------------------------- events

    def append_event(self, event: dict[str, Any]) -> None:
        with self.handle.session() as session:
            session.add(
                TaskEventModel(
                    id=event["event_id"], run_id=event["run_id"], sequence=event["sequence"],
                    event_type=event["event_type"], category=event.get("category", "SYSTEM"),
                    phase=event.get("phase", ""), status=event.get("status", ""),
                    message=event.get("message", ""), source=event.get("source", "aes"),
                    raw_reference=event.get("raw_reference", ""),
                    event_metadata=_dumps(event.get("metadata", {})),
                    timestamp=event.get("timestamp") or _now(),
                )
            )

    def list_events(self, run_id: str, limit: int = 500) -> list[dict[str, Any]]:
        with self.handle.session() as session:
            rows = session.scalars(
                select(TaskEventModel).where(TaskEventModel.run_id == run_id)
                .order_by(TaskEventModel.sequence.asc()).limit(limit)
            ).all()
            return [
                {"sequence": row.sequence, "event_type": row.event_type, "category": row.category,
                 "phase": row.phase, "status": row.status, "message": row.message,
                 "source": row.source, "metadata": _loads(row.event_metadata, {}), "timestamp": row.timestamp}
                for row in rows
            ]

    # ------------------------------------------------------------- artifacts

    def save_artifact(self, run_id: str, artifact_type: str, name: str, content: str) -> None:
        with self.handle.session() as session:
            session.add(
                TaskArtifactModel(
                    id=f"art-{run_id}-{artifact_type}", run_id=run_id,
                    artifact_type=artifact_type, name=name, content=content, created_at=_now(),
                )
            )

    def get_artifact(self, run_id: str, artifact_type: str) -> str:
        with self.handle.session() as session:
            row = session.scalar(
                select(TaskArtifactModel).where(
                    TaskArtifactModel.run_id == run_id,
                    TaskArtifactModel.artifact_type == artifact_type,
                )
            )
            return row.content if row else ""

    # ----------------------------------------------------------- test results

    def save_test_result(self, result: dict[str, Any]) -> None:
        with self.handle.session() as session:
            # A run may record several AES-executed commands (the primary test
            # command plus per-criterion evidence commands). Sequence the ids so
            # they never collide on the same run.
            seq = result.get("sequence")
            if seq is None:
                seq = session.scalar(
                    select(func.count()).select_from(TaskTestResultModel).where(
                        TaskTestResultModel.run_id == result["run_id"]
                    )
                )
                seq = int(seq or 0)
            session.add(
                TaskTestResultModel(
                    id=f"tr-{result['run_id']}-{seq}",
                    run_id=result["run_id"], command=result.get("command", ""),
                    exit_code=result.get("exit_code"), passed=result.get("passed", 0),
                    failed=result.get("failed", 0), skipped=result.get("skipped", 0),
                    stdout=result.get("stdout", ""), stderr=result.get("stderr", ""),
                    working_directory=result.get("working_directory", ""),
                    tree_ref=result.get("tree_ref", ""),
                    timed_out=bool(result.get("timed_out", False)),
                    snapshot=_dumps(result.get("snapshot", {})),
                    kind=result.get("kind", "primary"),
                    resolved_command=result.get("resolved_command", ""),
                    python_path=result.get("python_path", ""),
                    env_source=result.get("env_source", ""),
                    started_at=result.get("started_at", _now()),
                    completed_at=result.get("completed_at"),
                )
            )

    def get_test_results(self, run_id: str) -> list[dict[str, Any]]:
        with self.handle.session() as session:
            rows = session.scalars(
                select(TaskTestResultModel).where(TaskTestResultModel.run_id == run_id)
            ).all()
            return [
                {"command": row.command, "exit_code": row.exit_code, "passed": row.passed,
                 "failed": row.failed, "skipped": row.skipped, "stdout": row.stdout,
                 "stderr": row.stderr, "working_directory": row.working_directory,
                 "tree_ref": row.tree_ref, "timed_out": row.timed_out,
                 "snapshot": _loads(row.snapshot, {}), "kind": row.kind,
                 "resolved_command": row.resolved_command, "python_path": row.python_path,
                 "env_source": row.env_source,
                 "started_at": row.started_at, "completed_at": row.completed_at}
                for row in rows
            ]

    # ---------------------------------------------------------------- review

    def save_review(self, review: dict[str, Any]) -> None:
        with self.handle.session() as session:
            existing = session.scalar(
                select(TaskReviewModel).where(TaskReviewModel.run_id == review["run_id"])
            )
            if existing is None:
                session.add(
                    TaskReviewModel(
                        id=f"rv-{review['run_id']}", run_id=review["run_id"],
                        status=review["status"], checks=_dumps(review.get("checks", [])),
                        detail=review.get("detail", ""), created_at=_now(),
                    )
                )
            else:
                existing.status = review["status"]
                existing.checks = _dumps(review.get("checks", []))
                existing.detail = review.get("detail", "")

    def get_review(self, run_id: str) -> dict[str, Any] | None:
        with self.handle.session() as session:
            row = session.scalar(
                select(TaskReviewModel).where(TaskReviewModel.run_id == run_id)
            )
            if row is None:
                return None
            return {"run_id": row.run_id, "status": row.status,
                    "checks": _loads(row.checks, []), "detail": row.detail, "created_at": row.created_at}

    # -------------------------------------------------------------- decision

    def save_decision(self, run_id: str, decision: str, note: str) -> None:
        with self.handle.session() as session:
            session.add(
                TaskDecisionModel(
                    id=f"dec-{run_id}-{_now().timestamp():.0f}", run_id=run_id,
                    decision=decision, note=note, decided_at=_now(),
                )
            )

    def get_decisions(self, run_id: str) -> list[dict[str, Any]]:
        with self.handle.session() as session:
            rows = session.scalars(
                select(TaskDecisionModel).where(TaskDecisionModel.run_id == run_id)
            ).all()
            return [{"decision": row.decision, "note": row.note, "decided_at": row.decided_at} for row in rows]
