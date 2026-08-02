"""MCP Tool registry: specs, handlers and invocation pipeline (S11 §9)."""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

from jsonschema import Draft202012Validator

from aes_mcp.approval import ApprovalBridge
from aes_mcp.envelope import ResultEnvelope, new_request_id, new_trace_id
from aes_mcp.errors import (
    BlockedError,
    InvalidInputError,
    McpError,
    NotFoundError,
    map_service_error,
)
from aes_mcp.handles import OperationHandleStore
from aes_mcp.model import PermissionClass, ToolSpec
from aes_mcp.services import AesServices


def _default_dataset():
    from aes_evaluation.model.enums import CaseCategory, ResetStrategy
    from aes_evaluation.model.types import EvaluationCase, EvaluationDataset

    case = EvaluationCase(
        case_id="fixture-smoke",
        title="Fixture smoke case",
        category=CaseCategory.SINGLE_TURN,
        input="hello",
        expected_output="hello",
        required_facts=[],
        scorers=["exact_match"],
        gates=[
            {
                "gate_id": "g-exact",
                "metric_id": "score:exact_match",
                "type": "THRESHOLD",
                "operator": ">=",
                "expected": 1,
                "blocking": True,
            }
        ],
    )
    return EvaluationDataset(
        dataset_id="DS-MCP-DEFAULT",
        version="1.0.0",
        title="AES MCP default fixture dataset",
        description="Local deterministic smoke dataset (no network, no models).",
        project_profiles=["base-agent"],
        standard_snapshot="SNAP-MCP",
        cases=[case],
        reset_strategy=ResetStrategy.NONE,
        content_hash="mcp-default-dataset-v1",
    )


@dataclass
class ToolContext:
    host: str = "unknown"
    adapter: str = "unknown"
    protocol_version: str = ""
    approval_token: str = ""
    handle_store: OperationHandleStore | None = None
    integration_backend: Any | None = None
    allowed_roots: list[Path] = field(default_factory=list)
    redact: bool = True

    def validate_root(self, value: Any, *, tool: str) -> Path:
        if not isinstance(value, str) or not value.strip():
            raise InvalidInputError(f"{tool}: project path is required")
        root = Path(value).expanduser().resolve()
        if not self.allowed_roots:
            raise BlockedError(
                f"{tool}: no project roots are configured for this MCP server; "
                "start the server with --project-root to allow project access"
            )
        for allowed in self.allowed_roots:
            allowed = allowed.expanduser().resolve()
            if root == allowed or allowed in root.parents:
                return root
        raise BlockedError(f"{tool}: path {root} is outside the configured project roots")


Handler = Callable[[AesServices, dict[str, Any], ToolContext], dict[str, Any]]


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


def _rule_brief(rule: Any) -> dict[str, Any]:
    return {
        "rule_id": getattr(rule, "rule_id", ""),
        "rule_version": getattr(rule, "rule_version", ""),
        "title": getattr(rule, "title", ""),
        "level": getattr(getattr(rule, "level", ""), "value", str(getattr(rule, "level", ""))),
        "status": getattr(getattr(rule, "status", ""), "value", str(getattr(rule, "status", ""))),
        "domain": getattr(rule, "domain", ""),
        "category": getattr(rule, "category", ""),
        "scope": getattr(rule, "scope", ""),
    }


# ---------------------------------------------------------------- handlers


def _standard_list(services: AesServices, args: dict[str, Any], ctx: ToolContext) -> dict[str, Any]:
    rules = services.standards_service.list_rules(
        status=args.get("status") or None,
        domain=args.get("domain") or None,
        level=args.get("level") or None,
    )
    return {"rules": rules}


def _standard_get(services: AesServices, args: dict[str, Any], ctx: ToolContext) -> dict[str, Any]:
    rule = services.standards_repository.get_rule_version(
        args["rule_id"], args.get("version") or ""
    )
    if rule is None:
        raise NotFoundError(f"rule {args['rule_id']} not found")
    return {"rule": _rule_brief(rule)}


def _standard_resolve(services: AesServices, args: dict[str, Any], ctx: ToolContext) -> dict[str, Any]:
    release = args.get("release") or ""
    profile_ids = args.get("profile_ids") or []
    result: dict[str, Any] = {"release": release, "profile_ids": profile_ids}
    if profile_ids:
        resolved = services.standards_service.resolve_profiles(profile_ids)
        result["profiles"] = resolved
    if release:
        snap = services.standards_repository.get_release(release)
        result["release_found"] = snap is not None
    return result


def _standard_diff(services: AesServices, args: dict[str, Any], ctx: ToolContext) -> dict[str, Any]:
    return services.standards_service.diff(args["from_version"], args["to_version"])


def _profile_list(services: AesServices, args: dict[str, Any], ctx: ToolContext) -> dict[str, Any]:
    return {"profiles": services.standards_service.list_profiles()}


def _profile_get(services: AesServices, args: dict[str, Any], ctx: ToolContext) -> dict[str, Any]:
    return {"profile": services.standards_service.inspect_profile(args["profile_id"])}


def _profile_resolve(services: AesServices, args: dict[str, Any], ctx: ToolContext) -> dict[str, Any]:
    return {"resolution": services.standards_service.resolve_profiles(args["profile_ids"])}


def _knowledge_search(services: AesServices, args: dict[str, Any], ctx: ToolContext) -> dict[str, Any]:
    return services.search_knowledge(
        args["query"],
        top_k=args.get("top_k", 10),
        release=args.get("release", ""),
        profile=args.get("profile", ""),
        include_candidates=args.get("include_candidates", False),
        mode=args.get("mode", "hybrid"),
    )


def _knowledge_get(services: AesServices, args: dict[str, Any], ctx: ToolContext) -> dict[str, Any]:
    atom = services.knowledge_repository.get_atom(args["atom_id"])
    if atom is None:
        raise NotFoundError(f"knowledge atom {args['atom_id']} not found")
    sources = services.knowledge_repository.atom_sources(args["atom_id"])
    return {"atom": vars(atom), "sources": sources}


def _knowledge_context(services: AesServices, args: dict[str, Any], ctx: ToolContext) -> dict[str, Any]:
    atom_id = args["atom_id"]
    atom = services.knowledge_repository.get_atom(atom_id)
    if atom is None:
        raise NotFoundError(f"knowledge atom {atom_id} not found")
    sources = services.knowledge_repository.atom_sources(atom_id)
    related = services.knowledge_repository.atoms_for_block(
        sources[0]["block_id"]
    ) if sources else []
    return {
        "atom": vars(atom),
        "sources": sources,
        "related_atom_ids": [
            getattr(a, "atom_id", "") for a in related if getattr(a, "atom_id", "") != atom_id
        ],
    }


def _source_get(services: AesServices, args: dict[str, Any], ctx: ToolContext) -> dict[str, Any]:
    block = services.compiler_repository.get_block(args["block_id"])
    if block is None:
        raise NotFoundError(f"source block {args['block_id']} not found")
    return {"block": vars(block)}


def _source_trace(services: AesServices, args: dict[str, Any], ctx: ToolContext) -> dict[str, Any]:
    atom_id = args["atom_id"]
    atom = services.knowledge_repository.get_atom(atom_id)
    if atom is None:
        raise NotFoundError(f"knowledge atom {atom_id} not found")
    sources = services.knowledge_repository.atom_sources(atom_id)
    path = []
    for source in sources:
        block = services.compiler_repository.get_block(source.get("block_id", ""))
        if block is not None:
            path.append(
                {
                    "block_id": getattr(block, "block_id", ""),
                    "source_file": getattr(block, "file_path", ""),
                    "start_line": getattr(block, "start_line", 0),
                    "end_line": getattr(block, "end_line", 0),
                    "content_hash": getattr(block, "content_hash", ""),
                }
            )
    return {"atom_id": atom_id, "trace": path, "hop_count": len(path)}


def _evidence_path(services: AesServices, args: dict[str, Any], ctx: ToolContext) -> dict[str, Any]:
    return _source_trace(services, args, ctx)


def _experiment_list(services: AesServices, args: dict[str, Any], ctx: ToolContext) -> dict[str, Any]:
    items = services.experiment_repository.list_experiments(
        registry_status=args.get("status") or None,
        experiment_type=args.get("domain") or None,
    )
    return {
        "experiments": [
            {
                "experiment_id": getattr(e, "experiment_id", ""),
                "title": getattr(e, "title", ""),
                "registry_status": getattr(
                    getattr(e, "registry_status", ""), "value",
                    str(getattr(e, "registry_status", "")),
                ),
                "risk_level": getattr(
                    getattr(e, "risk_level", ""), "value",
                    str(getattr(e, "risk_level", "")),
                ),
            }
            for e in items
        ]
    }


def _experiment_get(services: AesServices, args: dict[str, Any], ctx: ToolContext) -> dict[str, Any]:
    return {"experiment": services.experiment_service.inspect(args["experiment_id"])}


def _experiment_status(services: AesServices, args: dict[str, Any], ctx: ToolContext) -> dict[str, Any]:
    return {"status": services.experiment_service.status(args["experiment_id"])}


def _experiment_prepare_plan(services: AesServices, args: dict[str, Any], ctx: ToolContext) -> dict[str, Any]:
    plan = services.experiment_service.plan(
        args["experiment_id"],
        manifest_version=args.get("manifest_version") or None,
    )
    approval = services.experiment_service.request_approval(
        args["experiment_id"],
        operation="run",
        scope="execute",
        reason=f"requested via MCP host {ctx.host}",
    )
    return {"plan": plan, "approval_id": approval.get("approval_id")}


def _experiment_run(services: AesServices, args: dict[str, Any], ctx: ToolContext) -> dict[str, Any]:
    experiment_id = args["experiment_id"]
    approval_id = ctx.approval_token or args.get("approval_id") or ""
    if not approval_id:
        raise BlockedError("aes_experiment_run requires an approved approval_id")
    record = services.experiment_repository.get_approval(approval_id)
    if record is None or getattr(record, "decision", "") != "APPROVED":
        raise BlockedError(f"approval {approval_id} is not approved")
    return services.experiment_service.run(
        experiment_id,
        manifest_version=args.get("manifest_version") or None,
        dry_run=bool(args.get("dry_run", False)),
    )


def _experiment_result(services: AesServices, args: dict[str, Any], ctx: ToolContext) -> dict[str, Any]:
    return {"result": services.experiment_service.result(args["run_id"])}


def _project_inspect(services: AesServices, args: dict[str, Any], ctx: ToolContext) -> dict[str, Any]:
    root = ctx.validate_root(args["project_path"], tool="aes_project_inspect")
    return services.inspector_service.inspect(
        root,
        declared_project_id=args.get("project_id", ""),
    )


def _project_inventory(services: AesServices, args: dict[str, Any], ctx: ToolContext) -> dict[str, Any]:
    root = ctx.validate_root(args["project_path"], tool="aes_project_inventory")
    result = services.inspector_service.inspect(
        root,
        declared_project_id=args.get("project_id", ""),
    )
    return {
        "project_id": result.get("project_id"),
        "inventory": result.get("inventory", {}),
        "detections": result.get("detections", []),
    }


def _project_profiles(services: AesServices, args: dict[str, Any], ctx: ToolContext) -> dict[str, Any]:
    root = ctx.validate_root(args["project_path"], tool="aes_project_profiles")
    result = services.inspector_service.inspect(root)
    return {
        "project_id": result.get("project_id"),
        "recommended_profiles": result.get("profiles", []),
    }


def _project_validate(services: AesServices, args: dict[str, Any], ctx: ToolContext) -> dict[str, Any]:
    root = ctx.validate_root(args["project_path"], tool="aes_project_validate")
    return services.audit_service.audit(
        root=root,
        project_id=args.get("project_id", ""),
        user_release=args.get("release", ""),
        user_profiles=args.get("profiles") or None,
        changed_only=bool(args.get("changed_only", False)),
    )


def _audit_get(services: AesServices, args: dict[str, Any], ctx: ToolContext) -> dict[str, Any]:
    audit = services.validator_repository.get_audit(args["audit_id"])
    if audit is None:
        raise NotFoundError(f"audit {args['audit_id']} not found")
    return {"audit": audit}


def _audit_compare(services: AesServices, args: dict[str, Any], ctx: ToolContext) -> dict[str, Any]:
    old = services.validator_repository.get_audit(args["old_audit_id"])
    new = services.validator_repository.get_audit(args["new_audit_id"])
    if old is None or new is None:
        raise NotFoundError("one of the audits was not found")
    return {"comparison": services.audit_service.compare(old, new)}


def _evaluation_plan(services: AesServices, args: dict[str, Any], ctx: ToolContext) -> dict[str, Any]:
    from aes_evaluation.dataset import load_dataset

    root = ctx.validate_root(args["project_path"], tool="aes_evaluation_plan")
    dataset_path = args.get("dataset_path") or ""
    dataset = load_dataset(Path(dataset_path)) if dataset_path else _default_dataset()
    return services.evaluation_service.plan(
        project_path=root,
        project_id=args.get("project_id", ""),
        dataset=dataset,
        adapter_id=args.get("adapter_id", "fixture"),
        config_version=args.get("config_version", "1"),
    )


def _evaluation_run(services: AesServices, args: dict[str, Any], ctx: ToolContext) -> dict[str, Any]:
    from aes_evaluation.dataset import load_dataset

    root = ctx.validate_root(args["project_path"], tool="aes_evaluation_run")
    approval_id = ctx.approval_token or args.get("approval_id") or ""
    if not approval_id or not services.evaluation_service.approvals.is_valid(approval_id):
        raise BlockedError("aes_evaluation_run requires a valid approved approval_id")
    dataset_path = args.get("dataset_path") or ""
    dataset = load_dataset(Path(dataset_path)) if dataset_path else _default_dataset()
    return services.evaluation_service.run(
        project_path=root,
        project_id=args.get("project_id", ""),
        dataset=dataset,
        approval_id=approval_id,
        adapter_id=args.get("adapter_id", "fixture"),
        config_version=args.get("config_version", "1"),
        enable_semantic_review=bool(args.get("enable_semantic_review", True)),
    )


def _evaluation_status(services: AesServices, args: dict[str, Any], ctx: ToolContext) -> dict[str, Any]:
    run = services.evaluation_repository.get_run(args["evaluation_run_id"])
    if run is None:
        raise NotFoundError(f"evaluation run {args['evaluation_run_id']} not found")
    return {"run": run}


def _evaluation_get(services: AesServices, args: dict[str, Any], ctx: ToolContext) -> dict[str, Any]:
    return _evaluation_status(services, args, ctx)


def _assurance_report(services: AesServices, args: dict[str, Any], ctx: ToolContext) -> dict[str, Any]:
    audit = services.validator_repository.get_audit(args["audit_id"])
    evaluation = services.evaluation_repository.get_run(args["evaluation_run_id"])
    if audit is None or evaluation is None:
        raise NotFoundError("audit or evaluation run not found")
    from aes_evaluation.reports import render_assurance

    return {
        "audit_id": args["audit_id"],
        "evaluation_run_id": args["evaluation_run_id"],
        "markdown": render_assurance(audit, evaluation, format="markdown"),
    }


def _workflow_list(services: AesServices, args: dict[str, Any], ctx: ToolContext) -> dict[str, Any]:
    return {"workflows": services.workflow_service.list()}


def _workflow_get(services: AesServices, args: dict[str, Any], ctx: ToolContext) -> dict[str, Any]:
    workflow = services.workflow_repository.get_workflow(
        args["workflow_id"], args.get("version") or ""
    )
    if workflow is None:
        raise NotFoundError(f"workflow {args['workflow_id']} not found")
    return {"workflow": workflow}


def _skill_list(services: AesServices, args: dict[str, Any], ctx: ToolContext) -> dict[str, Any]:
    return {"skills": services.skill_service.list()}


def _skill_get(services: AesServices, args: dict[str, Any], ctx: ToolContext) -> dict[str, Any]:
    return {"skill": services.skill_service.inspect(args["skill_id"])}


def _skill_validate(services: AesServices, args: dict[str, Any], ctx: ToolContext) -> dict[str, Any]:
    return services.skill_service.validate(args.get("skill_id", ""))


def _skill_test(services: AesServices, args: dict[str, Any], ctx: ToolContext) -> dict[str, Any]:
    return services.skill_service.test(args.get("skill_id", ""))


def _host_detect(services: AesServices, args: dict[str, Any], ctx: ToolContext) -> dict[str, Any]:
    if ctx.integration_backend is None:
        raise NotFoundError("integration backend is not configured on this server")
    return ctx.integration_backend.detect(host=args.get("host") or None)


def _host_capabilities(services: AesServices, args: dict[str, Any], ctx: ToolContext) -> dict[str, Any]:
    if ctx.integration_backend is None:
        raise NotFoundError("integration backend is not configured on this server")
    return ctx.integration_backend.capabilities(args["host"], surface=args.get("surface") or "")


def _integration_plan(services: AesServices, args: dict[str, Any], ctx: ToolContext) -> dict[str, Any]:
    if ctx.integration_backend is None:
        raise NotFoundError("integration backend is not configured on this server")
    return ctx.integration_backend.plan(
        host=args["host"],
        scope=args.get("scope", "project"),
        skills=args.get("skills") or None,
    )


def _integration_status(services: AesServices, args: dict[str, Any], ctx: ToolContext) -> dict[str, Any]:
    if ctx.integration_backend is None:
        raise NotFoundError("integration backend is not configured on this server")
    return ctx.integration_backend.status(host=args.get("host") or None)


HANDLERS: dict[str, Handler] = {
    "aes_standard_list": _standard_list,
    "aes_standard_get": _standard_get,
    "aes_standard_resolve": _standard_resolve,
    "aes_standard_diff": _standard_diff,
    "aes_profile_list": _profile_list,
    "aes_profile_get": _profile_get,
    "aes_profile_resolve": _profile_resolve,
    "aes_knowledge_search": _knowledge_search,
    "aes_knowledge_get": _knowledge_get,
    "aes_knowledge_context": _knowledge_context,
    "aes_source_get": _source_get,
    "aes_source_trace": _source_trace,
    "aes_evidence_path": _evidence_path,
    "aes_experiment_list": _experiment_list,
    "aes_experiment_get": _experiment_get,
    "aes_experiment_status": _experiment_status,
    "aes_experiment_prepare_plan": _experiment_prepare_plan,
    "aes_experiment_run": _experiment_run,
    "aes_experiment_result": _experiment_result,
    "aes_project_inspect": _project_inspect,
    "aes_project_inventory": _project_inventory,
    "aes_project_profiles": _project_profiles,
    "aes_project_validate": _project_validate,
    "aes_audit_get": _audit_get,
    "aes_audit_compare": _audit_compare,
    "aes_evaluation_plan": _evaluation_plan,
    "aes_evaluation_run": _evaluation_run,
    "aes_evaluation_status": _evaluation_status,
    "aes_evaluation_get": _evaluation_get,
    "aes_assurance_report": _assurance_report,
    "aes_workflow_list": _workflow_list,
    "aes_workflow_get": _workflow_get,
    "aes_skill_list": _skill_list,
    "aes_skill_get": _skill_get,
    "aes_skill_validate": _skill_validate,
    "aes_skill_test": _skill_test,
    "aes_host_detect": _host_detect,
    "aes_host_capabilities": _host_capabilities,
    "aes_integration_plan": _integration_plan,
    "aes_integration_status": _integration_status,
}


def _schema(*required: str, **properties: dict[str, Any]) -> dict[str, Any]:
    props = dict(properties)
    for name in required:
        props.setdefault(name, {"type": "string"})
    return {
        "type": "object",
        "properties": props,
        "required": list(required),
        "additionalProperties": False,
    }


_STRING = {"type": "string"}
_INT = {"type": "integer", "minimum": 1}
_BOOL = {"type": "boolean"}
_STRING_LIST = {"type": "array", "items": _STRING}

ALL_TOOL_SPECS: list[ToolSpec] = [
    ToolSpec("aes_standard_list", "1.0", "List standard rules", "List rules from the locked standard snapshot with optional filters", PermissionClass.READ_ONLY, _schema(status=_STRING, domain=_STRING, level=_STRING), {"type": "object"}, audit_policy="summary"),
    ToolSpec("aes_standard_get", "1.0", "Get a standard rule", "Return one rule by id and optional version", PermissionClass.READ_ONLY, _schema("rule_id", version=_STRING), {"type": "object"}),
    ToolSpec("aes_standard_resolve", "1.0", "Resolve standards for profiles", "Resolve applicable profiles and release snapshot", PermissionClass.READ_ONLY, _schema(release=_STRING, profile_ids=_STRING_LIST), {"type": "object"}),
    ToolSpec("aes_standard_diff", "1.0", "Diff two standard releases", "Compare two released standard versions", PermissionClass.READ_ONLY, _schema("from_version", "to_version"), {"type": "object"}),
    ToolSpec("aes_profile_list", "1.0", "List profiles", "List all registered agent project profiles", PermissionClass.READ_ONLY, _schema(), {"type": "object"}),
    ToolSpec("aes_profile_get", "1.0", "Get a profile", "Inspect one profile definition", PermissionClass.READ_ONLY, _schema("profile_id"), {"type": "object"}),
    ToolSpec("aes_profile_resolve", "1.0", "Resolve profiles", "Resolve the rule set of one or more profiles", PermissionClass.READ_ONLY, _schema("profile_ids"), {"type": "object"}),
    ToolSpec("aes_knowledge_search", "1.0", "Search knowledge", "Retrieve knowledge atoms with S7 citation evidence", PermissionClass.READ_ONLY, _schema("query", top_k=_INT, release=_STRING, profile=_STRING, include_candidates=_BOOL, mode=_STRING), {"type": "object"}, required_capabilities=["AES_KNOWLEDGE_QUERY"]),
    ToolSpec("aes_knowledge_get", "1.0", "Get knowledge atom", "Return one knowledge atom and its source blocks", PermissionClass.READ_ONLY, _schema("atom_id"), {"type": "object"}),
    ToolSpec("aes_knowledge_context", "1.0", "Knowledge context", "Return atom context: sources and related atoms", PermissionClass.READ_ONLY, _schema("atom_id"), {"type": "object"}),
    ToolSpec("aes_source_get", "1.0", "Get source block", "Return one source block by id", PermissionClass.READ_ONLY, _schema("block_id"), {"type": "object"}),
    ToolSpec("aes_source_trace", "1.0", "Trace atom to source", "Trace a knowledge atom back to book source blocks", PermissionClass.READ_ONLY, _schema("atom_id"), {"type": "object"}),
    ToolSpec("aes_evidence_path", "1.0", "Evidence path", "Alias for source tracing with hop metadata", PermissionClass.READ_ONLY, _schema("atom_id"), {"type": "object"}),
    ToolSpec("aes_experiment_list", "1.0", "List experiments", "List registered experiments with optional filters", PermissionClass.READ_ONLY, _schema(status=_STRING, domain=_STRING), {"type": "object"}),
    ToolSpec("aes_experiment_get", "1.0", "Get experiment", "Inspect one registered experiment", PermissionClass.READ_ONLY, _schema("experiment_id"), {"type": "object"}),
    ToolSpec("aes_experiment_status", "1.0", "Experiment status", "Return the lifecycle status of an experiment", PermissionClass.READ_ONLY, _schema("experiment_id"), {"type": "object"}),
    ToolSpec("aes_experiment_prepare_plan", "1.0", "Prepare experiment plan", "Build an execution plan and approval request", PermissionClass.PLAN, _schema("experiment_id", manifest_version=_INT), {"type": "object"}),
    ToolSpec("aes_experiment_run", "1.0", "Run experiment", "Execute an approved experiment through the S5 harness", PermissionClass.EXECUTION, _schema("experiment_id", approval_id=_STRING, manifest_version=_INT, dry_run=_BOOL), {"type": "object"}, approval_policy="explicit", timeout=300.0, idempotency="no"),
    ToolSpec("aes_experiment_result", "1.0", "Experiment result", "Return a persisted experiment result", PermissionClass.READ_ONLY, _schema("run_id"), {"type": "object"}),
    ToolSpec("aes_project_inspect", "1.0", "Inspect project", "Scan a project and detect architecture/profile signals", PermissionClass.ANALYSIS, _schema("project_path", project_id=_STRING), {"type": "object"}, path_scope="configured-roots", required_capabilities=["AES_PROJECT_INSPECT"]),
    ToolSpec("aes_project_inventory", "1.0", "Project inventory", "Return the structured project inventory", PermissionClass.ANALYSIS, _schema("project_path", project_id=_STRING), {"type": "object"}, path_scope="configured-roots"),
    ToolSpec("aes_project_profiles", "1.0", "Project profiles", "Recommend applicable profiles for a project", PermissionClass.ANALYSIS, _schema("project_path"), {"type": "object"}, path_scope="configured-roots"),
    ToolSpec("aes_project_validate", "1.0", "Validate project", "Run a static audit against the locked standard", PermissionClass.ANALYSIS, _schema("project_path", project_id=_STRING, release=_STRING, profiles=_STRING_LIST, changed_only=_BOOL), {"type": "object"}, path_scope="configured-roots", required_capabilities=["AES_STATIC_VALIDATE"], timeout=180.0),
    ToolSpec("aes_audit_get", "1.0", "Get audit", "Return a persisted static audit result", PermissionClass.READ_ONLY, _schema("audit_id"), {"type": "object"}),
    ToolSpec("aes_audit_compare", "1.0", "Compare audits", "Diff two persisted audits", PermissionClass.READ_ONLY, _schema("old_audit_id", "new_audit_id"), {"type": "object"}),
    ToolSpec("aes_evaluation_plan", "1.0", "Plan evaluation", "Build an S9 runtime evaluation plan and approval request", PermissionClass.PLAN, _schema("project_path", project_id=_STRING, dataset_path=_STRING, adapter_id=_STRING, config_version=_STRING), {"type": "object"}, path_scope="configured-roots", required_capabilities=["AES_RUNTIME_EVALUATE"]),
    ToolSpec("aes_evaluation_run", "1.0", "Run evaluation", "Execute an approved S9 runtime evaluation", PermissionClass.EXECUTION, _schema("project_path", project_id=_STRING, approval_id=_STRING, dataset_path=_STRING, adapter_id=_STRING, config_version=_STRING, enable_semantic_review=_BOOL), {"type": "object"}, path_scope="configured-roots", approval_policy="explicit", timeout=600.0, idempotency="no"),
    ToolSpec("aes_evaluation_status", "1.0", "Evaluation status", "Return a persisted evaluation run", PermissionClass.READ_ONLY, _schema("evaluation_run_id"), {"type": "object"}),
    ToolSpec("aes_evaluation_get", "1.0", "Get evaluation", "Return a persisted evaluation run result", PermissionClass.READ_ONLY, _schema("evaluation_run_id"), {"type": "object"}),
    ToolSpec("aes_assurance_report", "1.0", "Assurance report", "Combine a static audit with an evaluation run", PermissionClass.READ_ONLY, _schema("audit_id", "evaluation_run_id"), {"type": "object"}),
    ToolSpec("aes_workflow_list", "1.0", "List workflows", "List registered workflows", PermissionClass.READ_ONLY, _schema(), {"type": "object"}),
    ToolSpec("aes_workflow_get", "1.0", "Get workflow", "Return one workflow definition", PermissionClass.READ_ONLY, _schema("workflow_id", version=_STRING), {"type": "object"}),
    ToolSpec("aes_skill_list", "1.0", "List skills", "List canonical skills", PermissionClass.READ_ONLY, _schema(), {"type": "object"}),
    ToolSpec("aes_skill_get", "1.0", "Get skill", "Inspect one canonical skill", PermissionClass.READ_ONLY, _schema("skill_id"), {"type": "object"}),
    ToolSpec("aes_skill_validate", "1.0", "Validate skills", "Lint canonical skills", PermissionClass.ANALYSIS, _schema(skill_id=_STRING), {"type": "object"}),
    ToolSpec("aes_skill_test", "1.0", "Test skills", "Run the host-neutral skill evaluation", PermissionClass.ANALYSIS, _schema(skill_id=_STRING), {"type": "object"}, timeout=180.0),
    ToolSpec("aes_host_detect", "1.0", "Detect hosts", "Detect installed coding agent hosts and surfaces", PermissionClass.READ_ONLY, _schema(host=_STRING), {"type": "object"}),
    ToolSpec("aes_host_capabilities", "1.0", "Host capabilities", "Resolve the capability matrix of a host surface", PermissionClass.READ_ONLY, _schema("host", surface=_STRING), {"type": "object"}),
    ToolSpec("aes_integration_plan", "1.0", "Integration plan", "Build a dry-run integration plan for a host", PermissionClass.READ_ONLY, _schema("host", scope=_STRING, skills=_STRING_LIST), {"type": "object"}),
    ToolSpec("aes_integration_status", "1.0", "Integration status", "Report installed integrations and locks", PermissionClass.READ_ONLY, _schema(host=_STRING), {"type": "object"}),
]


class ToolRegistry:
    """Registry of MCP tools; performs validation, authorization and dispatch."""

    FORBIDDEN_TOOL_NAMES = {
        "run_arbitrary_command",
        "read_arbitrary_file",
        "write_arbitrary_file",
        "execute_python",
        "execute_shell",
        "delete_any_path",
        "modify_any_config",
        "install_any_package",
        "clone_any_repository",
    }

    def __init__(
        self,
        services: AesServices,
        *,
        approval_bridge: ApprovalBridge | None = None,
        handle_store: OperationHandleStore | None = None,
    ) -> None:
        self.services = services
        self.approval_bridge = approval_bridge or ApprovalBridge()
        self.handle_store = handle_store or OperationHandleStore()
        self.specs: dict[str, ToolSpec] = {spec.tool_id: spec for spec in ALL_TOOL_SPECS}
        assert not self.FORBIDDEN_TOOL_NAMES.intersection(self.specs)

    def list(self) -> list[dict[str, Any]]:
        return [
            {
                "tool_id": spec.tool_id,
                "version": spec.version,
                "title": spec.title,
                "description": spec.description,
                "permission_class": spec.permission_class,
                "input_schema": spec.input_schema,
                "path_scope": spec.path_scope,
                "network_scope": spec.network_scope,
                "approval_policy": spec.approval_policy,
            }
            for spec in self.specs.values()
        ]

    def spec(self, tool_id: str) -> ToolSpec | None:
        return self.specs.get(tool_id)

    def call(
        self,
        tool_id: str,
        arguments: dict[str, Any],
        ctx: ToolContext,
    ) -> ResultEnvelope:
        spec = self.specs.get(tool_id)
        if spec is None:
            from aes_mcp.errors import NotFoundError as _NF

            return ResultEnvelope.from_error(
                _NF(f"unknown tool {tool_id}"), tool_id=tool_id, tool_version="0"
            )
        envelope = ResultEnvelope(tool_id=tool_id, tool_version=spec.version)
        try:
            if not isinstance(arguments, dict):
                raise InvalidInputError(f"{tool_id}: arguments must be an object")
            Draft202012Validator(spec.input_schema).validate(arguments)
            decision = self.approval_bridge.authorize(
                spec, approval_token=ctx.approval_token, host=ctx.host
            )
            handler = HANDLERS[tool_id]
            started = time.perf_counter()
            result = handler(self.services, dict(arguments), ctx)
            envelope.complete({"result": result, "permission_decision": decision})
            envelope.diagnostics.append(
                {"elapsed_ms": round((time.perf_counter() - started) * 1000, 2)}
            )
            return envelope
        except McpError as exc:
            return ResultEnvelope.from_error(exc, tool_id=tool_id, tool_version=spec.version)
        except Exception as exc:  # noqa: BLE001 - map unknown service errors
            mapped = map_service_error(exc)
            return ResultEnvelope.from_error(
                mapped, tool_id=tool_id, tool_version=spec.version
            )
