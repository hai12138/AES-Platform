"""S13 E2: real-browser smoke of the project -> audit -> review loop.

Starts a real uvicorn server against a fresh product harness, imports the
examples/aes-demo-project (real files, offline deterministic validators, no
model), then drives the browser through: homepage -> import -> project detail
-> run audit -> audit detail -> review -> approve. Verifies state updates and
records any blocking console errors.
"""

from __future__ import annotations

import asyncio
import shutil
import socket
import threading
import time
from pathlib import Path

import pytest

from aes_api.app import create_app
from aes_api.security import SessionStore
from aes_api.services import build_product_services

REPO_ROOT = Path(__file__).resolve().parents[2]
DEMO = REPO_ROOT / "examples" / "aes-demo-project"
WEB_DIST = REPO_ROOT / "web" / "dist"


def _free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def _msedge_available() -> bool:
    return Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe").exists()


def _bootstrap_setup(base_url: str) -> None:
    import http.cookiejar
    import urllib.request

    cj = http.cookiejar.CookieJar()
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))
    req = urllib.request.Request(
        f"{base_url}/api/v1/session/bootstrap",
        data=b"{}",
        headers={"Content-Type": "application/json", "Origin": base_url},
    )
    opener.open(req).read()
    csrf = next((c.value for c in cj if c.name == "aes_csrf"), "")
    req = urllib.request.Request(
        f"{base_url}/api/v1/setup/run",
        data=b"{}",
        headers={"Content-Type": "application/json", "Origin": base_url, "x-csrf-token": csrf},
    )
    opener.open(req).read()
    # This smoke test exercises the dashboard -> import -> audit -> review loop.
    # The first-run welcome guide is a precondition for a fresh install and
    # redirects the root route, so dismiss onboarding (DB state, shared with the
    # browser session) before asserting the dashboard.
    req = urllib.request.Request(
        f"{base_url}/api/v1/experience/onboarding/dismiss",
        data=b"{}",
        headers={"Content-Type": "application/json", "Origin": base_url, "x-csrf-token": csrf},
    )
    opener.open(req).read()


def test_e2_smoke_project_audit_review(tmp_path: Path) -> None:
    pytest.importorskip("playwright.sync_api")
    if not _msedge_available():
        pytest.skip("Microsoft Edge not available for local browser verification")
    if not (WEB_DIST / "index.html").exists():
        pytest.skip("web/dist not built")

    demo = tmp_path / "demo"
    shutil.copytree(DEMO, demo)
    port = _free_port()
    base_url = f"http://127.0.0.1:{port}"

    services = build_product_services(install_root=tmp_path / "install", web_assets_dir=WEB_DIST)
    app = create_app(services, session_store=SessionStore(), web_assets_dir=WEB_DIST)
    import uvicorn

    config = uvicorn.Config(app, host="127.0.0.1", port=port, log_level="error")
    runner = uvicorn.Server(config)
    thread = threading.Thread(target=lambda: asyncio.run(runner.serve()), daemon=True)
    thread.start()
    deadline = time.time() + 20
    while time.time() < deadline:
        with socket.socket() as probe:
            if probe.connect_ex(("127.0.0.1", port)) == 0:
                break
        time.sleep(0.1)

    _bootstrap_setup(base_url)

    from playwright.sync_api import sync_playwright

    errors: list[str] = []
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(channel="msedge", headless=True, args=["--no-sandbox"])
            page = browser.new_page()
            page.on("console", lambda msg: errors.append(msg.text) if msg.type == "error" else None)

            # 1. Homepage / dashboard
            resp = page.goto(f"{base_url}/", wait_until="networkidle", timeout=30000)
            assert resp is not None and resp.status == 200
            page.wait_for_timeout(1200)
            body = page.inner_text("body")
            assert "首页" in body, f"dashboard missing; body={body[:200]}"
            assert "工作区状态" in body

            # 2. Import the demo project by pasting its absolute path
            page.goto(f"{base_url}/projects/import", wait_until="networkidle", timeout=30000)
            page.wait_for_selector("#project-path", timeout=15000)
            page.fill("#project-path", str(demo))
            page.click("button:has-text('导入项目')")
            page.wait_for_url(f"{base_url}/projects/**", timeout=30000)
            page.wait_for_timeout(1500)
            body = page.inner_text("body")
            assert "运行 Audit" in body, f"project detail missing; body={body[:200]}"

            # 3. Run an audit
            page.click("button:has-text('运行 Audit')")
            # audit runs synchronously; the page navigates to the audit detail
            page.wait_for_url(f"{base_url}/audits/**", timeout=60000)
            page.wait_for_timeout(1500)
            body = page.inner_text("body")
            assert "审计状态" in body or "发现项" in body, f"audit detail missing; body={body[:200]}"

            # 4. Enter review if REVIEW_REQUIRED, approve one finding
            if "查看并处理 Review" in page.inner_text("body"):
                page.click("a:has-text('查看并处理 Review')")
                page.wait_for_url(f"{base_url}/audits/**/review", timeout=30000)
                page.wait_for_timeout(1500)
                body = page.inner_text("body")
                assert "需处理" in body and "审查" in body
                if "批准" in body:
                    page.click("button:has-text('批准'):visible")
                    page.wait_for_timeout(1500)
                    body = page.inner_text("body")
                    assert "已处理" in body
            browser.close()
    finally:
        runner.should_exit = True
        thread.join(timeout=10)

    blocking = [
        e
        for e in errors
        if "401" not in e
        and "Failed to load resource" not in e
        and "frame-ancestors" not in e
    ]
    assert not blocking, f"console errors: {blocking}"
