"""Persistence for workflows."""

from __future__ import annotations

import json
from datetime import datetime
from typing import Any

from sqlalchemy import delete, select

from aes_workflows.model.types import WorkflowDefinition
from aes_workflows.storage.models import (
    WorkflowCapabilityRequirementModel,
    WorkflowDefinitionModel,
    WorkflowDiagnosticModel,
    WorkflowKnowledgeDependencyModel,
    WorkflowReviewModel,
    WorkflowStandardDependencyModel,
    WorkflowStepDependencyModel,
    WorkflowStepModel,
    WorkflowVersionModel,
)
from aes_storage.engine import StorageHandle


def _now() -> datetime:
    return datetime.now().astimezone().replace(tzinfo=None)


def _dumps(data: Any) -> str:
    return json.dumps(data, ensure_ascii=False, sort_keys=True)


def _loads(value: str | None, default: Any) -> Any:
    if not value:
        return default
    try:
        return json.loads(value)
    except json.JSONDecodeError:
        return default


class WorkflowRepository:
    def __init__(self, handle: StorageHandle) -> None:
        self.handle = handle

    def upsert_definition(self, workflow: WorkflowDefinition) -> None:
        with self.handle.session() as session:
            row = session.get(WorkflowDefinitionModel, workflow.workflow_id)
            now = _now()
            if row is None:
                session.add(
                    WorkflowDefinitionModel(
                        id=workflow.workflow_id,
                        workflow_id=workflow.workflow_id,
                        name=workflow.name,
                        title=workflow.title,
                        description=workflow.description,
                        current_version=workflow.version,
                        status=workflow.status.value,
                        category=workflow.category,
                        content_hash=workflow.content_hash,
                        created_at=now,
                        updated_at=now,
                    )
                )
            else:
                row.name = workflow.name
                row.title = workflow.title
                row.description = workflow.description
                row.current_version = workflow.version
                row.status = workflow.status.value
                row.category = workflow.category
                row.content_hash = workflow.content_hash
                row.updated_at = now
            session.flush()
            version_row = session.scalar(
                select(WorkflowVersionModel).where(
                    WorkflowVersionModel.workflow_id == workflow.workflow_id,
                    WorkflowVersionModel.version == workflow.version,
                )
            )
            if version_row is None:
                session.add(
                    WorkflowVersionModel(
                        id=f"wv-{workflow.workflow_id}-{workflow.version}",
                        workflow_id=workflow.workflow_id,
                        version=workflow.version,
                        payload=_dumps(workflow.to_dict()),
                        content_hash=workflow.content_hash,
                        created_at=now,
                    )
                )
            self._replace_steps(session, workflow)
            self._replace_dependencies(session, workflow)

    def _replace_steps(self, session, workflow: WorkflowDefinition) -> None:
        session.execute(
            delete(WorkflowStepModel).where(
                WorkflowStepModel.workflow_id == workflow.workflow_id,
                WorkflowStepModel.version == workflow.version,
            )
        )
        for index, step in enumerate(workflow.steps):
            session.add(
                WorkflowStepModel(
                    id=f"ws-{workflow.workflow_id}-{workflow.version}-{index}",
                    workflow_id=workflow.workflow_id,
                    version=workflow.version,
                    step_id=step.step_id,
                    step_type=step.step_type.value,
                    title=step.title,
                    payload=_dumps(
                        {
                            "step_id": step.step_id,
                            "step_type": step.step_type.value,
                            "title": step.title,
                            "description": step.description,
                            "depends_on": step.depends_on,
                            "capability": step.capability,
                            "approval_required": step.approval_required,
                            "timeout": step.timeout,
                            "max_iterations": step.max_iterations,
                            "command": step.command,
                            "failure_policy": step.failure_policy,
                        }
                    ),
                )
            )

    def _replace_dependencies(self, session, workflow: WorkflowDefinition) -> None:
        for model, key, values in (
            (
                WorkflowStepDependencyModel,
                "step_id",
                [
                    (step.step_id, dep)
                    for step in workflow.steps
                    for dep in step.depends_on
                ],
            ),
            (
                WorkflowCapabilityRequirementModel,
                "capability_id",
                [(cap, "required") for cap in workflow.required_capabilities]
                + [(cap, "optional") for cap in workflow.optional_capabilities],
            ),
            (
                WorkflowStandardDependencyModel,
                "rule_id",
                [(rule, "1.0.0") for rule in workflow.standard_dependencies],
            ),
            (
                WorkflowKnowledgeDependencyModel,
                "atom_id",
                [(atom, "") for atom in workflow.knowledge_dependencies],
            ),
        ):
            session.execute(
                delete(model).where(
                    model.workflow_id == workflow.workflow_id,
                    model.version == workflow.version,
                )
            )
            for index, (first, second) in enumerate(values):
                row = model(
                    id=f"{model.__tablename__}-{workflow.workflow_id}-{workflow.version}-{index}",
                    workflow_id=workflow.workflow_id,
                    version=workflow.version,
                    **{key: first},
                )
                if model is WorkflowStepDependencyModel:
                    row.depends_on = second  # type: ignore[attr-defined]
                elif model is WorkflowCapabilityRequirementModel:
                    row.required = second == "required"  # type: ignore[attr-defined]
                elif model is WorkflowStandardDependencyModel:
                    row.rule_version = second  # type: ignore[attr-defined]
                session.add(row)

    def get_workflow(self, workflow_id: str, version: str = "") -> dict[str, Any] | None:
        with self.handle.session() as session:
            row = session.get(WorkflowDefinitionModel, workflow_id)
            if row is None:
                return None
            version = version or row.current_version
            version_row = session.scalar(
                select(WorkflowVersionModel).where(
                    WorkflowVersionModel.workflow_id == workflow_id,
                    WorkflowVersionModel.version == version,
                )
            )
            if version_row is None:
                return None
            payload = _loads(version_row.payload, {})
            payload["status"] = row.status
            return payload

    def list_workflows(self) -> list[dict[str, Any]]:
        with self.handle.session() as session:
            rows = session.scalars(
                select(WorkflowDefinitionModel).order_by(WorkflowDefinitionModel.workflow_id)
            ).all()
            return [
                {
                    "workflow_id": row.workflow_id,
                    "name": row.name,
                    "current_version": row.current_version,
                    "status": row.status,
                    "content_hash": row.content_hash,
                }
                for row in rows
            ]

    def set_status(self, workflow_id: str, status: str) -> None:
        with self.handle.session() as session:
            row = session.get(WorkflowDefinitionModel, workflow_id)
            if row is not None:
                row.status = status
                row.updated_at = _now()

    def record_review(
        self,
        workflow_id: str,
        version: str,
        *,
        decision: str,
        reason: str,
        reviewer: str = "cli",
    ) -> None:
        with self.handle.session() as session:
            session.add(
                WorkflowReviewModel(
                    id=f"wr-{workflow_id}-{version}-{decision}",
                    workflow_id=workflow_id,
                    version=version,
                    reviewer_type="human",
                    reviewer_id=reviewer,
                    decision=decision,
                    reason=reason,
                    created_at=_now(),
                )
            )

    def add_diagnostic(
        self,
        workflow_id: str,
        *,
        version: str,
        level: str,
        code: str,
        message: str,
    ) -> None:
        with self.handle.session() as session:
            session.add(
                WorkflowDiagnosticModel(
                    id="wd-"
                    + __import__("aes_workflows.util", fromlist=["stable_hash"]).stable_hash(
                        workflow_id, version, code, message, length=24
                    ),
                    workflow_id=workflow_id,
                    version=version,
                    level=level,
                    code=code,
                    message=message,
                    created_at=_now(),
                )
            )
