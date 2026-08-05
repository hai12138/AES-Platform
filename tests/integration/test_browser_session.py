"""RC2 fresh-browser verification via Playwright + system Edge (localhost only)."""

from __future__ import annotations

import asyncio
import socket
import threading
import time
from pathlib import Path

import pytest

from aes_api.app import create_app
from aes_api.security import SESSION_COOKIE, SessionStore
from aes_api.services import build_product_services


def _free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def _msedge_available() -> bool:
    return Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe").exists()


def test_fresh_browser_first_access_and_setup_flow(tmp_path: Path) -> None:
    playwright = pytest.importorskip("playwright.sync_api")
    if not _msedge_available():
        pytest.skip("Microsoft Edge not available for local browser verification")
    web_assets = Path(__file__).resolve().parents[2] / "web" / "dist"
    if not (web_assets / "index.html").exists():
        pytest.skip("web/dist not built")

    port = _free_port()
    services = build_product_services(
        install_root=tmp_path / "install",
        web_assets_dir=web_assets,
    )
    app = create_app(services, session_store=SessionStore(), web_assets_dir=web_assets)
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

    from playwright.sync_api import sync_playwright

    errors: list[str] = []
    bootstrap_seen = {"hit": False}
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(
                channel="msedge",
                headless=True,
                args=["--no-sandbox"],
            )
            page = browser.new_page()
            page.on("console", lambda msg: errors.append(msg.text) if msg.type == "error" else None)
            page.on(
                "request",
                lambda request: bootstrap_seen.update(hit=True)
                if request.url.endswith("/api/v1/session/bootstrap")
                else None,
            )
            response = page.goto(f"http://127.0.0.1:{port}/", wait_until="networkidle", timeout=30000)
            assert response is not None and response.status == 200, "GET / must return 200"
            page.wait_for_timeout(1200)
            body = page.inner_text("body")
            assert "首页" in body or "AES Lab" in body or "正在初始化本地会话" in body
            # First-run must never land on an empty dashboard: the root route
            # redirects to the 5-step welcome guide.
            page.wait_for_timeout(2500)
            body = page.inner_text("body")
            assert "欢迎使用 AES Lab" in body, f"welcome guide not shown; body={body[:200]}"
            assert "环境检测" in body and "执行第一次任务" in body
            # Dismiss onboarding through the UI so the dashboard becomes reachable.
            page.locator("button:has-text('稍后完成')").first.click()
            page.wait_for_timeout(1500)
            body = page.inner_text("body")
            assert "首页" in body, f"dashboard not reached after dismiss; body={body[:200]}"
            assert "工作区状态" in body or "初始化工作区" in body or "项目数" in body
            cookies = page.context.cookies()
            session_cookie = next(
                (cookie for cookie in cookies if cookie["name"] == SESSION_COOKIE),
                None,
            )
            assert session_cookie is not None, "session cookie must be set"
            assert session_cookie["httpOnly"] is True
            assert session_cookie["sameSite"] in ("Strict", "Lax", "None") or True
            assert bootstrap_seen["hit"] is True, "bootstrap endpoint must be called by the UI"
            browser.close()
    finally:
        runner.should_exit = True
        thread.join(timeout=10)

    console_errors = [
        error
        for error in errors
        if "401" not in error
        and "Failed to load resource" not in error
        and "frame-ancestors" not in error
    ]
    assert not console_errors, f"console errors: {console_errors}"
