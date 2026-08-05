"""S13 Experience: first-run onboarding browser test (real Edge).

Verifies a fresh user is guided through the 5-step welcome instead of an empty
Dashboard, that the demo project can be created in one click, and that the
project step becomes done.
"""

from __future__ import annotations

import asyncio
import socket
import threading
import time
from pathlib import Path

import pytest

from aes_api.app import create_app
from aes_api.security import SessionStore
from aes_api.services import build_product_services

REPO_ROOT = Path(__file__).resolve().parents[2]
WEB_DIST = REPO_ROOT / "web" / "dist"


def _free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def _msedge_available() -> bool:
    return Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe").exists()


def test_first_run_welcome_and_demo_project(tmp_path: Path) -> None:
    pytest.importorskip("playwright.sync_api")
    if not _msedge_available():
        pytest.skip("Microsoft Edge not available")
    if not (WEB_DIST / "index.html").exists():
        pytest.skip("web/dist not built")

    port = _free_port()
    base = f"http://127.0.0.1:{port}"
    services = build_product_services(install_root=tmp_path / "install", web_assets_dir=WEB_DIST)
    app = create_app(services, session_store=SessionStore(), web_assets_dir=WEB_DIST)
    import uvicorn

    runner = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="error"))
    thread = threading.Thread(target=lambda: asyncio.run(runner.serve()), daemon=True)
    thread.start()
    deadline = time.time() + 20
    while time.time() < deadline:
        with socket.socket() as probe:
            if probe.connect_ex(("127.0.0.1", port)) == 0:
                break
        time.sleep(0.1)

    import http.cookiejar
    import json
    import urllib.request

    def api_post(path: str, body: dict, csrf: str = ""):
        req = urllib.request.Request(
            base + path,
            data=json.dumps(body).encode(),
            headers={"Content-Type": "application/json", "Origin": base, "x-csrf-token": csrf},
        )
        return json.loads(opener.open(req).read())

    try:
        cookiejar = http.cookiejar.CookieJar()
        opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cookiejar))
        req = urllib.request.Request(
            base + "/api/v1/session/bootstrap",
            data=b"{}",
            headers={"Content-Type": "application/json", "Origin": base},
        )
        opener.open(req).read()
        csrf = next(c.value for c in cookiejar if c.name == "aes_csrf")
        api_post("/api/v1/setup/run", {}, csrf)

        from playwright.sync_api import sync_playwright

        with sync_playwright() as p:
            browser = p.chromium.launch(channel="msedge", headless=True, args=["--no-sandbox"])
            page = browser.new_page()

            # Root route must lead to the welcome guide, not an empty dashboard.
            page.goto(f"{base}/", wait_until="networkidle", timeout=30000)
            page.wait_for_timeout(1200)
            body = page.inner_text("body")
            assert "欢迎使用 AES Lab" in body
            for label in ("环境检测", "Agent 配置", "Provider 配置", "导入体验项目", "执行第一次任务"):
                assert label in body

            # One-click demo experience: create copy -> import -> validate -> audit.
            page.locator("button:has-text('开始示例体验')").first.click()
            page.wait_for_timeout(6000)
            assert "/audits/" in page.url

            # The project step is now done.
            status_req = urllib.request.Request(base + "/api/v1/experience/onboarding")
            with opener.open(status_req) as resp:
                onboarding = json.loads(resp.read())["onboarding"]
            project_step = next(s for s in onboarding["steps"] if s["key"] == "project")
            assert project_step["done"] is True
            assert onboarding["project_count"] >= 1
            browser.close()
    finally:
        runner.should_exit = True
        thread.join(timeout=10)


def test_nl_project_creation_flow(tmp_path: Path) -> None:
    """Natural-language project creation: prompt -> reviewable architecture ->
    approve -> project scaffold -> first task (real Edge)."""
    pytest.importorskip("playwright.sync_api")
    if not _msedge_available():
        pytest.skip("Microsoft Edge not available")
    if not (WEB_DIST / "index.html").exists():
        pytest.skip("web/dist not built")

    port = _free_port()
    base = f"http://127.0.0.1:{port}"
    services = build_product_services(install_root=tmp_path / "install", web_assets_dir=WEB_DIST)
    app = create_app(services, session_store=SessionStore(), web_assets_dir=WEB_DIST)
    import uvicorn

    runner = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="error"))
    thread = threading.Thread(target=lambda: asyncio.run(runner.serve()), daemon=True)
    thread.start()
    deadline = time.time() + 20
    while time.time() < deadline:
        with socket.socket() as probe:
            if probe.connect_ex(("127.0.0.1", port)) == 0:
                break
        time.sleep(0.1)

    import http.cookiejar
    import json
    import urllib.request

    try:
        cookiejar = http.cookiejar.CookieJar()
        opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cookiejar))
        req = urllib.request.Request(
            base + "/api/v1/session/bootstrap",
            data=b"{}",
            headers={"Content-Type": "application/json", "Origin": base},
        )
        opener.open(req).read()
        csrf = next(c.value for c in cookiejar if c.name == "aes_csrf")
        def api_post(path: str, body: dict) -> dict:
            return json.loads(
                opener.open(
                    urllib.request.Request(
                        base + path,
                        data=json.dumps(body).encode(),
                        headers={"Content-Type": "application/json", "Origin": base, "x-csrf-token": csrf},
                    )
                ).read()
            )

        def api_get(path: str) -> dict:
            return json.loads(opener.open(urllib.request.Request(base + path)).read())

        api_post("/api/v1/setup/run", {})
        api_post("/api/v1/experience/onboarding/dismiss", {})

        from playwright.sync_api import sync_playwright

        console_errors: list[str] = []
        with sync_playwright() as p:
            browser = p.chromium.launch(channel="msedge", headless=True, args=["--no-sandbox"])
            page = browser.new_page()
            page.on("console", lambda msg: console_errors.append(msg.text) if msg.type == "error" else None)
            page.goto(f"{base}/projects/create", wait_until="networkidle", timeout=30000)
            page.wait_for_timeout(1200)
            page.fill("#create-prompt", "创建一个 Python FastAPI 项目，包含用户登录、JWT 和基础测试")
            page.click("button:has-text('生成架构方案')")
            page.wait_for_timeout(1200)
            # With no AES planning model configured, the S13 §4 gate requires an
            # explicit choice: confirm using the built-in template (never silent).
            if page.locator("button:has-text('我明确选择使用内置模板')").count() > 0:
                page.click("button:has-text('我明确选择使用内置模板')")
            page.wait_for_timeout(5000)
            body = page.inner_text("body")
            assert "项目目标" in body, f"architecture missing; body={body[:300]}"
            assert "技术栈" in body
            assert "实施步骤" in body
            assert "风险与待确认项" in body

            # Approve -> create the project scaffold (target dir pre-filled).
            page.click("button:has-text('批准架构并创建项目')")
            page.wait_for_timeout(6000)
            body = page.inner_text("body")
            assert "/projects/PRJ-" in page.url, f"no redirect; body={body[:400]} errors={console_errors}"
            # A first task was auto-created for the new project.
            projects = api_get("/api/v1/projects")["projects"]
            assert projects, f"no project created; body={body[:300]} errors={console_errors}"
            new_project = projects[0]["project_id"]
            tasks = api_get(f"/api/v1/e3/tasks?project_id={new_project}")["tasks"]
            assert tasks, "no first task created"
            browser.close()
    finally:
        runner.should_exit = True
        thread.join(timeout=10)
