"""API v1 routers: 26 resource groups delegating to application services (S13 §7)."""

from __future__ import annotations

import json
import time
import uuid
from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, HTTPException, Query, Request, Response
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from aes_api.config_center import ConfigCenterService
from aes_api.context import AppContext
from aes_api.e3.orchestration import TaskError
from aes_api.experience import E2Service, ExperienceError, open_path
from aes_api.project_generator import ProjectGenerationError, ProjectGeneratorService
from aes_api.security import ALLOWED_HOSTS, CSRF_COOKIE, SESSION_COOKIE
from aes_api.version import PRODUCT_VERSION, SCHEMA_VERSION, WEB_ASSET_VERSION


def _new_id(prefix: str) -> str:
    return f"{prefix}-" + uuid.uuid4().hex[:12].upper()


class HealthResponse(BaseModel):
    status: str
    version: str
    checks: list[dict[str, Any]]


class ErrorResponse(BaseModel):
    error: str
    code: str = "AES_API_ERROR"


class Paginated(BaseModel):
    items: list[Any]
    total: int
    page: int
    page_size: int


def _paginate(items: list[Any], page: int, page_size: int) -> dict[str, Any]:
    start = (page - 1) * page_size
    return {
        "items": items[start : start + page_size],
        "total": len(items),
        "page": page,
        "page_size": page_size,
    }


def register_routers(app: Any, context: AppContext) -> None:
    services = context.services
    e2 = E2Service(services)
    generator = ProjectGeneratorService(services)
    config_center = ConfigCenterService(services)

    @app.exception_handler(ExperienceError)
    async def experience_error_handler(_request: Request, exc: ExperienceError) -> Any:
        return JSONResponse(
            {"error": exc.message, "code": exc.code, "hint": exc.hint},
            status_code=exc.status,
        )

    @app.exception_handler(ProjectGenerationError)
    async def generation_error_handler(_request: Request, exc: ProjectGenerationError) -> Any:
        return JSONResponse({"error": exc.message, "code": exc.code}, status_code=exc.status)

    @app.exception_handler(TaskError)
    async def task_error_handler(_request: Request, exc: TaskError) -> Any:
        return JSONResponse(
            {"error": exc.message, "code": exc.code, "hint": getattr(exc, "hint", "")},
            status_code=exc.status,
        )

    # ---- local session bootstrap (RC2) ------------------------------------
    session_router = APIRouter(prefix="/api/v1/session", tags=["session"])

    @session_router.post("/bootstrap")
    def session_bootstrap(request: Request, response: Response) -> Any:
        ip = request.client.host if request.client else ""
        allowed_loopback = ip in ("127.0.0.1", "::1") or (
            ip == "testclient" and bool(getattr(request.app.state, "allow_test_loopback", False))
        )
        if not allowed_loopback:
            return JSONResponse({"error": "bootstrap requires loopback origin", "code": "AES_SESSION_SOURCE"}, status_code=403)
        host = request.headers.get("host", "")
        host_name = host.split(":")[0].strip("[]") if host else ""
        if not host_name or host_name not in ALLOWED_HOSTS:
            return JSONResponse({"error": "bootstrap host not allowed", "code": "AES_SESSION_HOST"}, status_code=403)
        origin = request.headers.get("origin", "")
        if not origin or origin == "null":
            return JSONResponse({"error": "bootstrap origin required", "code": "AES_SESSION_ORIGIN"}, status_code=403)
        expected_origin = f"{request.url.scheme}://{host}"
        if origin != expected_origin:
            return JSONResponse({"error": "bootstrap origin mismatch", "code": "AES_SESSION_ORIGIN"}, status_code=403)
        sec_fetch_site = request.headers.get("sec-fetch-site", "")
        if sec_fetch_site and sec_fetch_site not in ("same-origin", "none"):
            return JSONResponse({"error": "bootstrap fetch context invalid", "code": "AES_SESSION_ORIGIN"}, status_code=403)
        now = time.time()
        stamps = context.bootstrap_attempts.setdefault(ip, [])
        stamps[:] = [stamp for stamp in stamps if now - stamp < 60]
        if len(stamps) >= 10:
            return JSONResponse({"error": "bootstrap rate limit exceeded", "code": "AES_RATE_LIMITED"}, status_code=429)
        stamps.append(now)

        token = context.session_store.create()
        csrf = context.session_store.csrf_token(token)
        secure = request.url.scheme == "https"
        max_age = context.session_store.ttl_seconds()
        response.set_cookie(
            SESSION_COOKIE,
            token,
            httponly=True,
            samesite="strict",
            secure=secure,
            path="/",
            max_age=max_age,
        )
        response.set_cookie(
            CSRF_COOKIE,
            csrf,
            httponly=False,
            samesite="strict",
            secure=secure,
            path="/",
            max_age=max_age,
        )
        try:
            services.product_repository.save_security_event(
                {
                    "event_id": _new_id("SEC"),
                    "event_type": "session.bootstrap",
                    "severity": "INFO",
                    "payload": {"source_ip": ip},
                }
            )
        except Exception:
            pass
        return {
            "status": "OK",
            "setup_required": not services.setup_status()["initialized"],
            "expires_in": max_age,
        }

    app.include_router(session_router)

    # ---- system / health / setup -----------------------------------------
    system = APIRouter(prefix="/api/v1/system", tags=["system"])

    @system.get("/info")
    def system_info() -> dict[str, Any]:
        return {
            "product_version": PRODUCT_VERSION,
            "schema_version": SCHEMA_VERSION,
            "web_asset_version": WEB_ASSET_VERSION,
            "mode": services.dirs.mode,
        }

    @system.get("/diagnostics")
    def system_diagnostics() -> dict[str, Any]:
        return services.runtime.diagnostics()

    @system.get("/support-bundle")
    def support_bundle() -> dict[str, Any]:
        diagnostics = services.runtime.diagnostics()
        redacted = services.redactor.redact(diagnostics)
        return {"bundle_id": _new_id("BUN"), "status": "READY", "content": redacted}

    app.include_router(system)

    health = APIRouter(prefix="/api/v1/health", tags=["health"])

    @health.get("", response_model=HealthResponse)
    def health_check() -> HealthResponse:
        result = services.health.check()
        return HealthResponse(status=result["overall"], version=PRODUCT_VERSION, checks=result["checks"])

    app.include_router(health)

    setup = APIRouter(prefix="/api/v1/setup", tags=["setup"])

    @setup.get("/status")
    def setup_status() -> dict[str, Any]:
        return services.setup_status()

    @setup.post("/run")
    def setup_run(payload: dict[str, Any]) -> dict[str, Any]:
        result = services.setup_run(mode=payload.get("mode", "standard"))
        return result

    @setup.post("/reset")
    def setup_reset() -> dict[str, Any]:
        return {"status": "PLANNED", "message": "reset requires approval via CLI"}

    app.include_router(setup)

    # ---- dashboard --------------------------------------------------------
    dashboard = APIRouter(prefix="/api/v1/dashboard", tags=["dashboard"])

    @dashboard.get("")
    def dashboard_data() -> dict[str, Any]:
        data = e2.dashboard()
        # Backward-compatible aliases used by earlier frontend snapshots.
        data["version"] = data["product_version"]
        data["projects"] = data["project_count"]
        return data

    app.include_router(dashboard)

    # ---- first-run experience onboarding ----------------------------------
    experience = APIRouter(prefix="/api/v1/experience", tags=["experience"])

    @experience.get("/onboarding")
    def experience_onboarding() -> dict[str, Any]:
        return {"onboarding": e2.onboarding_status()}

    @experience.post("/onboarding/dismiss")
    def experience_onboarding_dismiss() -> dict[str, Any]:
        return e2.complete_onboarding()

    @experience.post("/demo-project")
    def experience_demo_project() -> dict[str, Any]:
        project = e2.create_demo_project()
        return {"project": project}

    @experience.post("/demo-experience")
    def experience_demo_experience() -> dict[str, Any]:
        """One-click demo experience: create copy -> import -> validate -> audit."""
        return e2.start_demo_experience()

    app.include_router(experience)

    # ---- generic registries (list/get) -----------------------------------
    # NOTE: "projects" is intentionally not in this registry — the E2 project
    # list endpoint below returns the real imported projects with audit state.
    registries = {
        "standards": lambda: services.standards.list_rules(),
        "profiles": lambda: services.standards.list_profiles(),
        "workflows": lambda: services.workflows.list(),
        "skills": lambda: services.skills.list(),
        "experiments": lambda: services.experiments.candidates(),
    }
    for group, fetcher in registries.items():
        router = APIRouter(prefix=f"/api/v1/{group}", tags=[group])

        def _make_list(selected_fetcher):
            @router.get("", response_model=Paginated, operation_id=f"{group}_list")
            def list_items(
                page: int = Query(1, ge=1),
                page_size: int = Query(50, ge=1, le=500),
            ) -> dict[str, Any]:
                return _paginate(selected_fetcher(), page, page_size)

            return list_items

        router.get("")(_make_list(fetcher))

        app.include_router(router)

    # ---- knowledge / evidence / retrieval ---------------------------------
    knowledge = APIRouter(prefix="/api/v1/knowledge", tags=["knowledge"])

    @knowledge.get("/atoms")
    def knowledge_atoms(status: str = "", page: int = 1, page_size: int = 50) -> dict[str, Any]:
        atoms = services.knowledge.list_atoms(status=status or None)
        return _paginate([vars(a) for a in atoms], page, page_size)

    app.include_router(knowledge)

    retrieval = APIRouter(prefix="/api/v1/retrieval", tags=["retrieval"])

    @retrieval.get("/search")
    def retrieval_search(q: str = Query(...), top_k: int = 10) -> dict[str, Any]:
        return services.retrieval.search_knowledge(q, top_k=top_k)

    app.include_router(retrieval)

    # ---- audits / evaluations / assurance ---------------------------------
    audits = APIRouter(prefix="/api/v1/audits", tags=["audits"])

    @audits.get("")
    def audits_list(project_id: str = "") -> dict[str, Any]:
        return {"audits": e2.list_audits(project_id)}

    @audits.post("")
    def audits_create(payload: dict[str, Any]) -> dict[str, Any]:
        audit = e2.create_audit(str(payload.get("project_id", "")))
        return {"audit": audit}

    @audits.get("/{audit_id}")
    def audit_get(audit_id: str) -> dict[str, Any]:
        return {"audit": e2.get_audit(audit_id)}

    @audits.get("/{audit_id}/review")
    def audit_review(audit_id: str) -> dict[str, Any]:
        return {"review": e2.get_review(audit_id)}

    @audits.post("/{audit_id}/review")
    def audit_review_apply(audit_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        result = e2.apply_review(
            audit_id,
            str(payload.get("finding_id", "")),
            str(payload.get("decision", "")),
            note=str(payload.get("note", "")),
        )
        return result

    @audits.post("/{audit_id}/review/batch")
    def audit_review_apply_batch(audit_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        """Bulk approve/reject. Either explicit finding_ids or a filter
        (severity/category/file) selects the actionable subset; every bulk
        action is a plain upsert (idempotent) and never touches code."""
        return e2.apply_review_batch(
            audit_id,
            str(payload.get("decision", "")),
            finding_ids=list(payload.get("finding_ids") or []),
            filter=payload.get("filter") or {},
            note=str(payload.get("note", "")),
        )

    @audits.get("/{audit_id}/review-guidance")
    def audit_review_guidance(audit_id: str) -> dict[str, Any]:
        return {"guidance": e2.review_guidance()}

    @audits.post("/{audit_id}/fix-task-draft")
    def audit_review_fix_task_draft(audit_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        """Preview a repair-task draft (goal / findings / evidence / scope /
        acceptance / test command / priority / budget) before the user creates
        it. Nothing is written."""
        return e2.build_fix_task_draft(
            audit_id,
            list(payload.get("finding_ids", [])),
            execution_profile_id=str(payload.get("execution_profile_id", "")),
        )

    @audits.post("/{audit_id}/fix-task")
    def audit_review_fix_task(audit_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        return e2.create_fix_task(
            audit_id,
            list(payload.get("finding_ids", [])),
            execution_profile_id=str(payload.get("execution_profile_id", "")),
            priority=str(payload.get("priority", "MEDIUM")),
            max_rounds=int(payload.get("max_rounds") or 3),
            test_command=str(payload.get("test_command", "")),
        )

    app.include_router(audits)

    evaluations = APIRouter(prefix="/api/v1/evaluations", tags=["evaluations"])

    @evaluations.get("/{run_id}")
    def evaluation_get(run_id: str) -> dict[str, Any]:
        run = services.evaluation.repository.get_run(run_id)
        if run is None:
            raise HTTPException(status_code=404, detail="evaluation not found")
        return {"run": run}

    app.include_router(evaluations)

    assurance = APIRouter(prefix="/api/v1/assurance", tags=["assurance"])

    @assurance.get("/{audit_id}/{run_id}")
    def assurance_get(audit_id: str, run_id: str) -> dict[str, Any]:
        return {"audit_id": audit_id, "evaluation_run_id": run_id}

    app.include_router(assurance)

    # ---- projects / migrations --------------------------------------------
    projects = APIRouter(prefix="/api/v1/projects", tags=["projects"])

    @projects.get("")
    def projects_list() -> dict[str, Any]:
        return {"projects": e2.list_projects()}

    @projects.post("/import")
    def projects_import(payload: dict[str, Any]) -> dict[str, Any]:
        project = e2.import_project(str(payload.get("path", "")))
        return {"project": project}

    # NOTE: literal routes (/generate, /create, /workspace) MUST be declared
    # before the {project_id} captures below, or FastAPI would treat the literal
    # segment as a project_id and 404 the natural-language endpoints.
    @projects.post("/generate")
    def project_generate(payload: dict[str, Any]) -> dict[str, Any]:
        """Natural-language architecture proposal (no files written yet)."""
        return generator.generate_architecture(
            str(payload.get("prompt", "")),
            str(payload.get("execution_profile_id", "")),
        )

    @projects.post("/create")
    def project_create(payload: dict[str, Any]) -> dict[str, Any]:
        """Create a project from an approved architecture (writes files now)."""
        return generator.create_project(
            str(payload.get("prompt", "")),
            payload.get("architecture") or {},
            str(payload.get("target_path", "")),
            str(payload.get("execution_profile_id", "")),
            str(payload.get("test_command", "")),
            str(payload.get("python_runtime", "")),
        )

    @projects.get("/workspace")
    def project_workspace() -> dict[str, Any]:
        return {"workspace": generator.workspace()}

    @projects.get("/{project_id}")
    def project_get(project_id: str) -> dict[str, Any]:
        return {"project": e2.get_project(project_id)}

    @projects.post("/{project_id}/refresh")
    def project_refresh(project_id: str) -> dict[str, Any]:
        return {"project": e2.refresh_project(project_id)}

    @projects.post("/{project_id}/open")
    def project_open(project_id: str) -> dict[str, Any]:
        return e2.open_project(project_id)

    @projects.delete("/{project_id}")
    def project_remove(project_id: str) -> dict[str, Any]:
        return e2.remove_project(project_id)

    @projects.get("/{project_id}/baseline")
    def project_baseline(project_id: str) -> dict[str, Any]:
        baseline = services.repository.latest_baseline(project_id)
        if baseline is None:
            raise HTTPException(status_code=404, detail="no baseline")
        return {"baseline": baseline}

    @projects.get("/{project_id}/gaps")
    def project_gaps(project_id: str) -> dict[str, Any]:
        return {"gaps": services.repository.list_gaps(project_id)}

    app.include_router(projects)

    migrations = APIRouter(prefix="/api/v1/migrations", tags=["migrations"])

    @migrations.get("/{plan_id}")
    def migration_get(plan_id: str) -> dict[str, Any]:
        plan = services.repository.get_migration_plan(plan_id)
        if plan is None:
            raise HTTPException(status_code=404, detail="migration plan not found")
        return {"plan": plan}

    app.include_router(migrations)

    # ---- mcp / hosts / integrations ---------------------------------------
    mcp = APIRouter(prefix="/api/v1/mcp", tags=["mcp"])

    @mcp.get("/status")
    def mcp_status() -> dict[str, Any]:
        return {"server_version": "0.1.0", "protocols": ["2025-11-25", "2026-07-28"], "running": False}

    app.include_router(mcp)

    hosts = APIRouter(prefix="/api/v1/hosts", tags=["hosts"])

    @hosts.get("")
    def hosts_list() -> dict[str, Any]:
        return {"detection": services.integration.detect()}

    app.include_router(hosts)

    integrations = APIRouter(prefix="/api/v1/integrations", tags=["integrations"])

    @integrations.get("")
    def integrations_list() -> dict[str, Any]:
        return services.integration.status()

    app.include_router(integrations)

    # ---- operations -------------------------------------------------------
    operations = APIRouter(prefix="/api/v1/operations", tags=["operations"])

    @operations.get("")
    def operations_list() -> dict[str, Any]:
        return {"operations": services.operations.list()}

    @operations.post("")
    def operations_create(payload: dict[str, Any]) -> dict[str, Any]:
        return services.operations.create(
            operation_type=payload.get("operation_type", "generic"),
            cancellable=bool(payload.get("cancellable", False)),
            idempotency_key=payload.get("idempotency_key", ""),
        )

    @operations.get("/{operation_id}")
    def operations_get(operation_id: str) -> dict[str, Any]:
        operation = services.operations.get(operation_id)
        if operation is None:
            raise HTTPException(status_code=404, detail="operation not found")
        return {"operation": operation}

    app.include_router(operations)

    # ---- backups ----------------------------------------------------------
    backups = APIRouter(prefix="/api/v1/backups", tags=["backups"])

    @backups.get("")
    def backups_list() -> dict[str, Any]:
        return {"backups": services.backup.list()}

    @backups.post("")
    def backups_create() -> dict[str, Any]:
        return services.backup.create()

    @backups.get("/{backup_id}")
    def backups_get(backup_id: str) -> dict[str, Any]:
        return {"backup": services.backup.inspect(backup_id)}

    app.include_router(backups)

    # ---- updates ----------------------------------------------------------
    updates = APIRouter(prefix="/api/v1/updates", tags=["updates"])

    @updates.get("/status")
    def updates_status() -> dict[str, Any]:
        return services.update.status()

    @updates.post("/apply")
    def updates_apply(payload: dict[str, Any]) -> dict[str, Any]:
        source = payload.get("release_source", "")
        if not source:
            raise HTTPException(status_code=400, detail="release_source is required")
        return services.update.apply(source, approved=bool(payload.get("approved", False)))

    app.include_router(updates)

    # ---- settings / diagnostics / sources / book / evidence ---------------
    settings = APIRouter(prefix="/api/v1/settings", tags=["settings"])

    @settings.get("")
    def settings_list() -> dict[str, Any]:
        return {"settings": services.product_repository.list_product_settings()}

    @settings.get("/catalog")
    def settings_catalog() -> dict[str, Any]:
        """Productized configuration center: grouped, Chinese-labelled items."""
        return config_center.catalog()

    @settings.post("/values")
    def settings_values_save(payload: dict[str, Any]) -> dict[str, Any]:
        key = str(payload.get("key", "")).strip()
        if not key:
            raise HTTPException(status_code=400, detail="key is required")
        services.product_repository.save_product_setting(
            key, str(payload.get("value", "")), source="USER"
        )
        return {"key": key, "value": str(payload.get("value", ""))}

    @settings.post("/open-logs")
    def settings_open_logs() -> dict[str, Any]:
        return e2.open_logs()

    @settings.post("/open-workspace")
    def settings_open_workspace() -> dict[str, Any]:
        return e2.open_workspace()

    app.include_router(settings)

    diagnostics = APIRouter(prefix="/api/v1/diagnostics", tags=["diagnostics"])

    @diagnostics.get("")
    def diagnostics_get() -> dict[str, Any]:
        return services.runtime.diagnostics()

    app.include_router(diagnostics)

    sources = APIRouter(prefix="/api/v1/sources", tags=["sources"])

    @sources.get("/definitions")
    def sources_definitions() -> dict[str, Any]:
        return {"definitions": []}

    app.include_router(sources)

    book = APIRouter(prefix="/api/v1/book", tags=["book"])

    @book.get("/status")
    def book_status() -> dict[str, Any]:
        return {"status": "NOT_CONFIGURED", "message": "book compilation requires approved source sync"}

    app.include_router(book)

    evidence = APIRouter(prefix="/api/v1/evidence", tags=["evidence"])

    @evidence.get("/graph")
    def evidence_graph() -> dict[str, Any]:
        return {"nodes": [], "edges": []}

    app.include_router(evidence)

    # ---- e3: generic hosts / providers / profiles / tasks -----------------
    e3 = APIRouter(prefix="/api/v1/e3", tags=["e3"])

    @e3.get("/hosts")
    def e3_hosts_list() -> dict[str, Any]:
        return {"hosts": services.e3.list_agent_hosts()}

    @e3.get("/hosts/{host_type}")
    def e3_host_status(host_type: str) -> dict[str, Any]:
        return {"host": services.e3.host_status(host_type)}

    @e3.post("/hosts/{host_type}/detect")
    def e3_host_detect(host_type: str) -> dict[str, Any]:
        return {"host": services.e3.detect_host(host_type)}

    @e3.post("/hosts/{host_type}/test")
    def e3_host_test(host_type: str) -> dict[str, Any]:
        return services.e3.test_host(host_type)

    @e3.get("/providers")
    def e3_providers_list() -> dict[str, Any]:
        return {"providers": services.e3.list_providers()}

    @e3.get("/profiles")
    def e3_profiles_list() -> dict[str, Any]:
        return {"profiles": services.e3.list_profiles()}

    @e3.get("/providers/{provider_type}")
    def e3_provider_status(provider_type: str) -> dict[str, Any]:
        return {"provider": services.e3.provider_status(provider_type)}

    @e3.post("/providers/config")
    def e3_provider_config(payload: dict[str, Any]) -> dict[str, Any]:
        return {"provider": services.e3.save_provider_config(payload)}

    @e3.post("/providers/{provider_type}/test")
    def e3_provider_test(provider_type: str) -> dict[str, Any]:
        return services.e3.test_provider_connection(provider_type)

    @e3.post("/providers/{provider_type}/remove")
    def e3_provider_remove(provider_type: str) -> dict[str, Any]:
        return services.e3.remove_provider_config(provider_type)

    # ---- model-service connections (multi-instance, S13 §2) ---------------
    @e3.get("/model-services")
    def e3_model_connections_list() -> dict[str, Any]:
        return {"connections": services.e3.list_model_connections()}

    @e3.post("/model-services")
    def e3_model_connections_create(payload: dict[str, Any]) -> dict[str, Any]:
        return {"connection": services.e3.create_model_connection(payload)}

    @e3.get("/model-services/{connection_id}")
    def e3_model_connection_get(connection_id: str) -> dict[str, Any]:
        return {"connection": services.e3.get_model_connection(connection_id)}

    @e3.patch("/model-services/{connection_id}")
    def e3_model_connection_update(connection_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        return {"connection": services.e3.update_model_connection(connection_id, payload)}

    @e3.post("/model-services/{connection_id}/copy")
    def e3_model_connection_copy(connection_id: str) -> dict[str, Any]:
        return {"connection": services.e3.copy_model_connection(connection_id)}

    @e3.post("/model-services/{connection_id}/test")
    def e3_model_connection_test(connection_id: str) -> dict[str, Any]:
        return {"result": services.e3.test_model_connection(connection_id)}

    @e3.post("/model-services/{connection_id}/set-default")
    def e3_model_connection_default(connection_id: str) -> dict[str, Any]:
        return {"connection": services.e3.set_default_connection(connection_id)}

    @e3.post("/model-services/{connection_id}/enabled")
    def e3_model_connection_enabled(connection_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        return {"connection": services.e3.set_connection_enabled(
            connection_id, bool(payload.get("enabled", True)))}

    @e3.get("/model-services/{connection_id}/references")
    def e3_model_connection_references(connection_id: str) -> dict[str, Any]:
        return services.e3.connection_references(connection_id)

    @e3.delete("/model-services/{connection_id}")
    def e3_model_connection_delete(connection_id: str) -> dict[str, Any]:
        return services.e3.delete_model_connection(connection_id)

    # ---- planning-model diagnosis (S13 §4) + effective-source preview ------
    @e3.get("/planning-model/status")
    def e3_planning_model_status() -> dict[str, Any]:
        return services.e3.planning_model_status()

    @e3.get("/execution-profiles/{profile_id}/effective-source")
    def e3_execution_profile_effective(profile_id: str) -> dict[str, Any]:
        return services.e3.effective_model_source(profile_id)

    @e3.get("/execution-profiles")
    def e3_profiles_execution() -> dict[str, Any]:
        return {"profiles": services.e3.list_execution_profiles()}

    @e3.post("/execution-profiles")
    def e3_profiles_execution_create(payload: dict[str, Any]) -> dict[str, Any]:
        return {"profile": services.e3.create_execution_profile(payload)}

    # ---- execution-profile lifecycle (S13 §1: edit/copy/enable/delete/refs) --
    @e3.get("/execution-profiles/{profile_id}")
    def e3_profile_get(profile_id: str) -> dict[str, Any]:
        profile = services.e3.repo.get_execution_profile(profile_id)
        if profile is None:
            raise HTTPException(status_code=404, detail="执行方案不存在")
        return {"profile": profile}

    @e3.patch("/execution-profiles/{profile_id}")
    def e3_profile_update(profile_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        return {"profile": services.e3.update_execution_profile(profile_id, payload)}

    @e3.post("/execution-profiles/{profile_id}/copy")
    def e3_profile_copy(profile_id: str) -> dict[str, Any]:
        return {"profile": services.e3.copy_execution_profile(profile_id)}

    @e3.post("/execution-profiles/{profile_id}/enabled")
    def e3_profile_enabled(profile_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        return {"profile": services.e3.set_profile_enabled(profile_id, bool(payload.get("enabled", True)))}

    @e3.delete("/execution-profiles/{profile_id}")
    def e3_profile_delete(profile_id: str) -> dict[str, Any]:
        return services.e3.delete_execution_profile(profile_id)

    @e3.get("/execution-profiles/{profile_id}/references")
    def e3_profile_references(profile_id: str) -> dict[str, Any]:
        return services.e3.profile_references(profile_id)

    # ---- unified budget rules (S13 §2): the single source the UI reads -------
    @e3.get("/budget-rules")
    def e3_budget_rules() -> dict[str, Any]:
        from aes_api.e3.config import (
            DEFAULT_MODEL_REQUESTS,
            MAX_MODEL_REQUESTS,
            MIN_MODEL_REQUESTS,
        )

        return {
            "min_model_requests": MIN_MODEL_REQUESTS,
            "max_model_requests": MAX_MODEL_REQUESTS,
            "default_model_requests": DEFAULT_MODEL_REQUESTS,
        }

    @e3.get("/tasks")
    def e3_tasks_list(project_id: str = "") -> dict[str, Any]:
        return {"tasks": services.e3.list_tasks(project_id)}

    @e3.post("/tasks")
    def e3_tasks_create(payload: dict[str, Any]) -> dict[str, Any]:
        task = services.e3.create_task(
            str(payload.get("project_id", "")),
            str(payload.get("title", "")),
            str(payload.get("goal", "")),
        )
        return {"task": task}

    @e3.get("/tasks/{task_id}")
    def e3_task_get(task_id: str) -> dict[str, Any]:
        return {"task": services.e3.get_task(task_id)}

    @e3.post("/tasks/{task_id}/plan")
    def e3_task_plan(task_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        return {"plan": services.e3.generate_plan(task_id, str(payload.get("execution_profile_id", "")))}

    @e3.post("/tasks/{task_id}/plan/{plan_id}/approve")
    def e3_task_plan_approve(task_id: str, plan_id: str) -> dict[str, Any]:
        return {"plan": services.e3.approve_plan(task_id, plan_id)}

    @e3.post("/tasks/{task_id}/run")
    def e3_task_run(task_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        return {
            "run": services.e3.start_run(
                task_id,
                str(payload.get("execution_profile_id", "")),
                host_kind=str(payload.get("host_kind", "command")),
            )
        }

    @e3.get("/tasks/{task_id}/runs")
    def e3_task_runs(task_id: str) -> dict[str, Any]:
        return {"runs": services.e3.repo.list_runs(task_id)}

    @e3.get("/runs/{run_id}")
    def e3_run_get(run_id: str) -> dict[str, Any]:
        return {"run": services.e3.get_run(run_id)}

    @e3.post("/runs/{run_id}/cancel")
    def e3_run_cancel(run_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        return {"run": services.e3.cancel_run(
            run_id,
            reason=str(payload.get("reason", "")),
            actor=str(payload.get("actor", "web")),
        )}

    # ---- task lifecycle (S13 §3: void / archive / clone) --------------------
    @e3.post("/tasks/{task_id}/void")
    def e3_task_void(task_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        return {"task": services.e3.void_task(
            task_id,
            reason=str(payload.get("reason", "")),
            actor=str(payload.get("actor", "web")),
        )}

    @e3.post("/tasks/{task_id}/archive")
    def e3_task_archive(task_id: str) -> dict[str, Any]:
        return {"task": services.e3.archive_task(task_id, actor="web")}

    @e3.post("/tasks/{task_id}/clone")
    def e3_task_clone(task_id: str) -> dict[str, Any]:
        return {"task": services.e3.clone_task(task_id, actor="web")}

    @e3.post("/runs/{run_id}/decide")
    def e3_run_decide(run_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        return {
            "run": services.e3.decide(
                run_id, str(payload.get("decision", "")), str(payload.get("note", ""))
            )
        }

    @e3.post("/runs/{run_id}/restore")
    def e3_run_restore(run_id: str) -> dict[str, Any]:
        return services.e3.restore_baseline(run_id)

    @e3.get("/runs/{run_id}/report")
    def e3_run_report(run_id: str, format: str = "json") -> dict[str, Any]:
        return {"report": services.e3.export_report(run_id, format)}

    app.include_router(e3)

    # ---- error mapping ----------------------------------------------------
    @app.exception_handler(Exception)
    async def unhandled_error(_request: Request, exc: Exception) -> Any:
        from fastapi.responses import JSONResponse

        return JSONResponse(
            {"error": "internal error", "code": "AES_API_ERROR"},
            status_code=500,
        )
