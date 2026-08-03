"""FastAPI application factory for the AES local product (S13 §7-§8)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from aes_api.context import AppContext
from aes_api.routers import register_routers
from aes_api.security import SessionStore, WebSecurityHeaders
from aes_api.version import PRODUCT_VERSION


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

    @app.middleware("http")
    async def session_middleware(request: Request, call_next: Any) -> Any:
        path = request.url.path
        public = path.startswith("/health") or path == "/api/openapi.json"
        if path.startswith("/api/v1/"):
            parts = path.split("/")
            public = public or (len(parts) > 3 and parts[3] in ("system", "setup", "health"))
        if not public:
            token = request.cookies.get("aes_session")
            session = context.session_store.get(token) if token else None
            if session is None:
                return JSONResponse({"error": "unauthorized"}, status_code=401)
            if request.method in ("POST", "PUT", "PATCH", "DELETE"):
                csrf = request.headers.get("x-csrf-token", "")
                if not context.session_store.csrf_valid(token, csrf):
                    return JSONResponse({"error": "csrf validation failed"}, status_code=403)
        return await call_next(request)

    @app.middleware("http")
    async def security_middleware(request: Request, call_next: Any) -> Any:
        host = request.headers.get("host", "")
        host_name = host.split(":")[0].strip("[]") if host else ""
        if host_name and host_name not in ("127.0.0.1", "localhost", "::1", "testserver"):
            return JSONResponse({"error": "host not allowed"}, status_code=403)
        origin = request.headers.get("origin", "")
        if origin and "://" in origin:
            origin_host = origin.split("://", 1)[1].split("/", 1)[0].split(":")[0]
            if origin_host not in ("127.0.0.1", "localhost", "::1", "testserver"):
                return JSONResponse({"error": "origin not allowed"}, status_code=403)
        response = await call_next(request)
        for key, value in WebSecurityHeaders.headers().items():
            response.headers[key] = value
        response.headers["Access-Control-Allow-Origin"] = ""
        return response

    register_routers(app, context)

    if web_assets_dir is not None and Path(web_assets_dir).exists():
        assets = Path(web_assets_dir)
        if (assets / "index.html").exists():
            app.mount("/", StaticFiles(directory=str(assets), html=True), name="web")

    return app
