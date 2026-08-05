"""S13 Final Human Acceptance — real-browser UI checks against the E4 artifact.

Drives the packaged backend's bundled web UI (msedge + Playwright) for the
user-visible acceptance points that API checks cannot cover:

- Deterministic hidden behind developer mode; MiMo/DeepSeek as presets
- secret masking (no plaintext keys on the page)
- model-role clarity (config center) + execution-profile control modes
- task detail: effective executor / control mode / connection / model and the
  distinct event-origin labels + test-executor resolution
- planning-model gate: explicit banner + template confirmation (no silent fallback)

Usage:
  python scripts/acceptance/browser_ui_checks.py --base http://127.0.0.1:8444 --task TASK-XXX
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from s13_acceptance_client import ArtifactClient

REPO = Path(__file__).resolve().parents[2]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", default="http://127.0.0.1:8444")
    parser.add_argument("--task", default="")
    args = parser.parse_args()

    # API client used to toggle the planning connection for the gate check.
    api = ArtifactClient(args.base)
    api.bootstrap()

    results: dict[str, object] = {}

    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        browser = p.chromium.launch(channel="msedge", headless=True, args=["--no-sandbox"])
        page = browser.new_page()
        page.goto(f"{args.base}/providers", wait_until="networkidle", timeout=30000)
        page.wait_for_timeout(1200)

        # ---- Deterministic hidden behind developer mode ----
        page.click("button:has-text('添加模型服务')")
        page.wait_for_timeout(500)
        options = page.locator("#conn-type option").all_inner_texts()
        results["deterministic_hidden_non_dev"] = not any("Deterministic" in o for o in options)
        page.click("button:has-text('上一步')")  # closes the wizard at step 0
        page.wait_for_timeout(300)

        page.locator("label:has-text('开发者模式')").click()
        page.wait_for_timeout(300)
        page.click("button:has-text('添加模型服务')")
        page.wait_for_timeout(500)
        options_dev = page.locator("#conn-type option").all_inner_texts()
        results["deterministic_shown_in_dev"] = any("Deterministic" in o for o in options_dev)

        # ---- MiMo / DeepSeek as presets, not independent providers ----
        page.click("button:has-text('下一步')")  # step 0 -> step 1 (供应商预设)
        page.wait_for_timeout(300)
        preset_text = page.inner_text("body")
        results["presets_are_compatible"] = (
            "Xiaomi MiMo" in preset_text and "预设" in preset_text
            and "不是独立 Provider 类型" in preset_text
        )
        page.click("button:has-text('上一步')")  # back to step 0
        page.click("button:has-text('上一步')")  # step 0 -> close
        page.locator("label:has-text('开发者模式')").click()
        page.wait_for_timeout(300)

        # ---- secret masking: no plaintext keys anywhere ----
        body = page.inner_text("body")
        results["secret_masked_in_ui"] = (
            "本会话密钥（界面不显示明文）" in body
            and "secret-aaaa" not in body and "secret-bbbb" not in body
        )
        results["no_plaintext_key_visible"] = "secret-aaaa" not in body

        page.close()

        # ---- execution-profile control-mode labels ----
        page = browser.new_page()
        page.goto(f"{args.base}/execution-profiles", wait_until="networkidle", timeout=30000)
        page.wait_for_timeout(1200)
        ep = page.inner_text("body")
        results["execution_profile_modes"] = (
            "AES 指定模型服务" in ep
            and "Host 自行管理模型" in ep
        )
        page.close()

        # ---- config center role clarity ----
        page = browser.new_page()
        page.goto(f"{args.base}/settings", wait_until="networkidle", timeout=30000)
        page.wait_for_timeout(1500)
        cfg = page.inner_text("body")
        results["role_clarity"] = all(
            s in cfg for s in ("AES 规划模型", "AES 审查模型", "Coding Agent 模型")
        )
        results["chinese_module_names"] = all(
            s in cfg for s in ("Coding Agent 执行器", "模型服务", "执行方案")
        )
        page.close()

        # ---- task detail: effective model source + control mode + events ----
        if args.task:
            page = browser.new_page()
            page.goto(f"{args.base}/tasks/{args.task}", wait_until="networkidle", timeout=30000)
            page.wait_for_timeout(2000)
            td = page.inner_text("body")
            results["task_detail_effective_source"] = all(
                s in td for s in ("模型来源", "最终生效模型")
            )
            results["task_detail_control_mode"] = "AES 指定模型服务" in td or "Host 自行管理模型" in td
            results["task_detail_event_sources"] = all(
                s in td for s in ("Coding Agent", "AES 测试执行器", "独立审查器")
            )
            results["task_detail_runtime_evidence"] = all(
                s in td for s in ("解析后命令", "Python 路径", "解释器来源")
            )
            results["task_detail_exit_code"] = "exit 0" in td or "通过 1" in td
            page.close()

        # ---- planning-model gate (disable planning connections first) ----
        planning_capable = [
            c["connection_id"]
            for c in api.list_connections()["connections"]
            if c.get("purpose") in ("planning", "any")
        ]
        for cid in planning_capable:
            api.set_connection_enabled(cid, False)
        page = browser.new_page()
        page.goto(f"{args.base}/projects/create", wait_until="networkidle", timeout=30000)
        page.wait_for_timeout(1200)
        gate_banner = page.inner_text("body")
        results["planning_gate_banner"] = "当前未配置可用的 AES 规划模型" in gate_banner
        page.fill("#create-prompt", "创建一个 FastAPI 项目")
        page.click("button:has-text('生成架构方案')")
        page.wait_for_timeout(800)
        dialog = page.inner_text("body")
        results["planning_gate_confirm_dialog"] = "我明确选择使用内置模板" in dialog
        # Cancel the confirmation (explicit user choice, no silent generation).
        page.click("button:has-text('取消')")
        page.wait_for_timeout(300)
        results["no_silent_template_generated"] = "项目目标" not in page.inner_text("body")
        page.close()
        browser.close()

        # restore
        for cid in planning_capable:
            api.set_connection_enabled(cid, True)

    print(json.dumps(results, ensure_ascii=False, indent=2))
    ok = all(results.values())
    return 0 if ok else 1


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    raise SystemExit(main())
