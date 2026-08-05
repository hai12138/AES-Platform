"""S13 E3: real-browser smoke of the code-task loop (Fixture Host).

Starts a real uvicorn server against a fresh harness, then drives the browser
through: settings (Claude Code detect + MiMo config) -> import demo -> create
task -> plan -> approve -> run (Fixture Host, triggered via API so no model is
called) -> view events/diff/tests/review -> approve result -> restart and verify
history persists.

The Fixture Host is explicitly NOT reported as a real Claude Code gate.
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


def _api_post(opener, base, path, body, csrf=""):
    import json
    import urllib.request

    req = urllib.request.Request(
        base + path,
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json", "Origin": base, "x-csrf-token": csrf},
    )
    return json.loads(opener.open(req).read())


def _bootstrap(opener, base, cookiejar=None) -> str:
    import urllib.request

    req = urllib.request.Request(
        base + "/api/v1/session/bootstrap",
        data=b"{}",
        headers={"Content-Type": "application/json", "Origin": base},
    )
    opener.open(req).read()
    jar = cookiejar if cookiejar is not None else getattr(opener, "cookiejar", None) or []
    return next((c.value for c in jar if c.name == "aes_csrf"), "")


def _wait_run(opener, client_url: str, run_id: str, timeout: int = 60) -> dict:
    import json

    for _ in range(timeout):
        with opener.open(f"{client_url}/api/v1/e3/runs/{run_id}") as resp:
            run = json.loads(resp.read())["run"]
        if run["status"] in ("COMPLETED", "FAILED", "CANCELLED"):
            return run
        time.sleep(1)
    raise AssertionError("run did not finish in time")


def test_e3_smoke_fixture(tmp_path: Path) -> None:
    pytest.importorskip("playwright.sync_api")
    if not _msedge_available():
        pytest.skip("Microsoft Edge not available")
    if not (WEB_DIST / "index.html").exists():
        pytest.skip("web/dist not built")

    demo = tmp_path / "demo"
    shutil.copytree(DEMO, demo)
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
    import urllib.request

    cookiejar = http.cookiejar.CookieJar()
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cookiejar))
    csrf = _bootstrap(opener, base, cookiejar)
    _api_post(opener, base, "/api/v1/setup/run", {}, csrf)
    project = _api_post(opener, base, "/api/v1/projects/import", {"path": str(demo)}, csrf)["project"]
    task = _api_post(
        opener, base, "/api/v1/e3/tasks",
        {"project_id": project["project_id"], "title": "E3 smoke", "goal": "add timeouts and tests"}, csrf,
    )["task"]
    plan = _api_post(opener, base, f"/api/v1/e3/tasks/{task['task_id']}/plan", {}, csrf)["plan"]
    _api_post(opener, base, f"/api/v1/e3/tasks/{task['task_id']}/plan/{plan['plan_id']}/approve", {}, csrf)

    # Trigger the run with the FIXTURE host (no model calls) via the API.
    run = _api_post(opener, base, f"/api/v1/e3/tasks/{task['task_id']}/run", {"host_kind": "fixture"}, csrf)["run"]
    run_id = run["run_id"]
    _wait_run(opener, base, run_id)

    from playwright.sync_api import sync_playwright

    errors: list[str] = []
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(channel="msedge", headless=True, args=["--no-sandbox"])
            page = browser.new_page()
            page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)

            # Settings: the productized Configuration Center renders with the
            # generic Agent Host / Model Provider / Execution Profile groups.
            page.goto(f"{base}/settings", wait_until="networkidle", timeout=30000)
            page.wait_for_timeout(1500)
            body = page.inner_text("body")
            assert "配置中心" in body
            assert "Agent Host" in body
            assert "Model Provider" in body
            assert "Execution Profile" in body
            assert "推荐预设" in body

            # Tasks list.
            page.goto(f"{base}/tasks", wait_until="networkidle", timeout=30000)
            page.wait_for_timeout(1000)
            assert "E3 smoke" in page.inner_text("body")

            # Task detail: plan + approved + run record with events/diff/tests/review.
            page.goto(f"{base}/tasks/{task['task_id']}", wait_until="networkidle", timeout=30000)
            page.wait_for_timeout(2000)
            body = page.inner_text("body")
            assert "执行计划" in body
            assert "批准计划" in body or "启动任务" in body
            assert run_id in body
            assert "事件" in body
            assert "AES 审查" in body
            assert "PASS" in body or "REVIEW" in body or "通过" in body

            # Approve the result via the UI.
            approve_btn = page.locator("button:has-text('批准结果')")
            if approve_btn.count() > 0:
                approve_btn.first.click()
                page.wait_for_timeout(1500)
            browser.close()
    finally:
        runner.should_exit = True
        thread.join(timeout=10)

    blocking = [e for e in errors if "401" not in e and "Failed to load resource" not in e]
    assert not blocking, f"console errors: {blocking}"

    # Restart and verify history persists.
    services2 = build_product_services(install_root=tmp_path / "install", web_assets_dir=WEB_DIST)
    app2 = create_app(services2, session_store=SessionStore(), web_assets_dir=WEB_DIST)
    runner2 = uvicorn.Server(uvicorn.Config(app2, host="127.0.0.1", port=port, log_level="error"))
    thread2 = threading.Thread(target=lambda: asyncio.run(runner2.serve()), daemon=True)
    thread2.start()
    deadline = time.time() + 20
    while time.time() < deadline:
        with socket.socket() as probe:
            if probe.connect_ex(("127.0.0.1", port)) == 0:
                break
        time.sleep(0.1)
    cookiejar2 = http.cookiejar.CookieJar()
    opener2 = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cookiejar2))
    _bootstrap(opener2, base, cookiejar2)
    with opener2.open(f"{base}/api/v1/e3/runs/{run_id}") as resp:
        import json

        persisted = json.loads(resp.read())["run"]
    assert persisted["run_id"] == run_id
    assert persisted["review"] is not None
    assert persisted["diff"]
    runner2.should_exit = True
    thread2.join(timeout=10)
