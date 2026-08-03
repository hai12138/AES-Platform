"""FastAPI application factory for the AES local product (S13 §7-§8, RC2).

Route classification is explicit and exact; the default policy is deny.
Only the public SPA shell, minimal health and the local session bootstrap
endpoint are reachable without a session.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any
from urllib.parse import unquote

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from aes_api.context import AppContext
from aes_api.routers import register_routers
from aes_api.security import ALLOWED_HOSTS, SESSION_COOKIE, SessionStore, WebSecurityHeaders
from aes_api.version import PRODUCT_VERSION


def _classify(path: str, method: str) -> str:
    """Return an explicit route classification; unknown paths are DENY."""
    if path == "/api/v1/session/bootstrap":
        return "PUBLIC_SESSION_BOOTSTRAP"
    if path in ("/api/v1/health", "/health"):
        return "PUBLIC_HEALTH"
    if path.startswith("/api/"):
        return "AUTHENTICATED" if method in ("GET", "HEAD") else "AUTHENTICATED_STATE_CHANGE"
    if path.startswith("/mcp/"):
        return "AUTHENTICATED"
    if method in ("GET", "HEAD"):
        # Public SPA shell, built static assets and client-side routes only.
        return "PUBLIC_STATIC"
    return "DENY"


def create_app(
    services: Any,
    *,
    session_store: SessionStore | None = None,
    web_assets_dir: str | Path | None = None,
) -> FastAPI:
    context = AppContext(services, session_store or SessionStore())
    app = FastAPI(
        title="AES Lab Local API",
        version=PRODUCT_VERSION,
        docs_url="/api/docs",
        openapi_url="/api/openapi.json",
    )
    app.state.context = context
    app.state.allow_test_loopback = False

    @app.middleware("http")
    async def session_middleware(request: Request, call_next: Any) -> Any:
        path = request.url.path
        classification = _classify(path, request.method)
        if classification in ("PUBLIC_STATIC", "PUBLIC_HEALTH", "PUBLIC_SESSION_BOOTSTRAP"):
            return await call_next(request)
        if classification in ("AUTHENTICATED", "AUTHENTICATED_STATE_CHANGE"):
            token = request.cookies.get(SESSION_COOKIE)
            session = context.session_store.get(token) if token else None
            if session is None:
                return JSONResponse({"error": "unauthorized"}, status_code=401)
            if request.method in ("POST", "PUT", "PATCH", "DELETE"):
                csrf = request.headers.get("x-csrf-token", "")
                if not context.session_store.csrf_valid(token, csrf):
                    return JSONResponse({"error": "csrf validation failed"}, status_code=403)
            return await call_next(request)
        if path.startswith("/api/") or path.startswith("/mcp/"):
            return JSONResponse({"error": "not found"}, status_code=404)
        # DENY: unknown static path or non-API route -> 404 (no SPA fallback for unknown).
        return JSONResponse({"error": "not found"}, status_code=404)

    @app.middleware("http")
    async def security_middleware(request: Request, call_next: Any) -> Any:
        decoded_path = unquote(request.url.path)
        if any(segment == ".." for segment in decoded_path.split("/")) or "..\\" in decoded_path:
            return JSONResponse({"error": "path not allowed"}, status_code=403)
        host = request.headers.get("host", "")
        host_name = host.split(":")[0].strip("[]") if host else ""
        if host_name and host_name not in ALLOWED_HOSTS:
            return JSONResponse({"error": "host not allowed"}, status_code=403)
        origin = request.headers.get("origin", "")
        if origin and "://" in origin:
            origin_host = origin.split("://", 1)[1].split("/", 1)[0].split(":")[0]
            if origin_host not in ALLOWED_HOSTS:
                return JSONResponse({"error": "origin not allowed"}, status_code=403)
        response = await call_next(request)
        for key, value in WebSecurityHeaders.headers().items():
            response.headers[key] = value
        response.headers["Access-Control-Allow-Origin"] = ""
        return response

    register_routers(app, context)

    if web_assets_dir is not None and (Path(web_assets_dir) / "index.html").exists():
        assets = Path(web_assets_dir)
        assets_dir = assets / "assets"
        if assets_dir.exists():
            app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="web-assets")

        @app.get("/", include_in_schema=False)
        async def index_route() -> FileResponse:
            return FileResponse(str(assets / "index.html"), media_type="text/html")

        @app.get("/index.html", include_in_schema=False)
        async def index_html_route() -> FileResponse:
            return FileResponse(str(assets / "index.html"), media_type="text/html")

        @app.get("/{full_path:path}", include_in_schema=False)
        async def spa_fallback(full_path: str) -> Any:
            """SPA fallback for client-side routes; never serves API/MCP/download paths."""
            if full_path.startswith(("api/", "mcp/", "assets/", "downloads/")):
                return JSONResponse({"error": "not found"}, status_code=404)
            return FileResponse(str(assets / "index.html"), media_type="text/html")

    return app
