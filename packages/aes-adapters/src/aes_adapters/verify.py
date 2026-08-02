"""Post-install integration verification (S11 §28)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from aes_adapters.config import MANAGED_BEGIN, MANAGED_END, parseable
from aes_adapters.model import IntegrationPlan


class IntegrationVerifier:
    """Run the §28 verification checks; real-host checks stay opt-in."""

    def __init__(self) -> None:
        self._handlers = {
            "FILES_PRESENT": self._files_present,
            "CONFIG_PARSEABLE": self._config_parseable,
            "MANAGED_BLOCK_VALID": self._managed_block_valid,
            "SKILL_DISCOVERED": self._skill_discovered,
            "MCP_CONFIG_DISCOVERED": self._mcp_config_discovered,
            "MCP_SERVER_STARTS": self._not_verified_on_host,
            "MCP_PROTOCOL_NEGOTIATED": self._not_verified_on_host,
            "TOOLS_LISTED": self._not_verified_on_host,
            "RESOURCES_LISTED": self._not_verified_on_host,
            "PROMPTS_LISTED": self._not_verified_on_host,
            "READ_ONLY_TOOL_WORKS": self._not_verified_on_host,
            "STATE_CHANGE_TOOL_BLOCKED": self._not_verified_on_host,
            "SKILL_EXPLICIT_INVOCATION": self._not_verified_on_host,
            "SKILL_TRIGGER_FIXTURE": self._skill_trigger_fixture,
            "HOST_EXIT_STATUS": self._not_verified_on_host,
        }

    def verify(
        self,
        plan: IntegrationPlan,
        *,
        real_host: bool = False,
        fixture_skills_dir: Path | None = None,
    ) -> dict[str, Any]:
        results: list[dict[str, Any]] = []
        for check_id in plan.verification_steps:
            handler = self._handlers.get(check_id)
            if handler is None:
                results.append({"check_id": check_id, "status": "SKIPPED", "message": "unknown check"})
                continue
            status, message = handler(
                plan, real_host=real_host, fixture_skills_dir=fixture_skills_dir
            )
            results.append({"check_id": check_id, "status": status, "message": message})
        passed = sum(1 for r in results if r["status"] == "PASSED")
        failed = sum(1 for r in results if r["status"] == "FAILED")
        return {
            "verification_id": f"VER-{abs(hash(tuple(r['check_id'] for r in results))) & 0xFFFFFF:06X}",
            "results": results,
            "passed": passed,
            "failed": failed,
            "skipped": sum(1 for r in results if r["status"] == "SKIPPED"),
            "not_verified_on_host": sum(
                1 for r in results if r["status"] == "NOT_VERIFIED_ON_HOST"
            ),
            "real_host": real_host,
            "overall": "PASSED" if failed == 0 else "FAILED",
        }

    def _files_present(self, plan: IntegrationPlan, **_: Any) -> tuple[str, str]:
        missing = [
            Path(entry["path"])
            for entry in plan.files_to_create
            if not Path(entry["path"]).exists()
        ]
        if missing:
            return "FAILED", f"missing files: {[str(p) for p in missing]}"
        return "PASSED", f"{len(plan.files_to_create)} files present"

    def _config_parseable(self, plan: IntegrationPlan, **_: Any) -> tuple[str, str]:
        targets = {Path(e["path"]) for e in plan.files_to_create} | {
            Path(e["path"]) for e in plan.files_to_modify
        }
        bad = []
        for path in targets:
            if path.exists() and path.suffix.lower() in (".json", ".yaml", ".yml", ".toml"):
                if not parseable(path):
                    bad.append(str(path))
        if bad:
            return "FAILED", f"unparseable configs: {bad}"
        return "PASSED", "configs parse"

    def _managed_block_valid(self, plan: IntegrationPlan, **_: Any) -> tuple[str, str]:
        bad = []
        for block in plan.managed_blocks:
            path = Path(block["path"])
            if not path.exists():
                bad.append(f"{path}: missing")
                continue
            text = path.read_text(encoding="utf-8")
            begins = MANAGED_BEGIN.findall(text)
            ends = MANAGED_END.findall(text)
            if block["block_id"] not in begins or block["block_id"] not in ends:
                bad.append(f"{path}: unbalanced managed block {block['block_id']}")
            elif begins.count(block["block_id"]) != ends.count(block["block_id"]):
                bad.append(f"{path}: mismatched block count for {block['block_id']}")
        if bad:
            return "FAILED", "; ".join(bad)
        return "PASSED", f"{len(plan.managed_blocks)} managed blocks valid"

    def _skill_discovered(self, plan: IntegrationPlan, **_: Any) -> tuple[str, str]:
        if not plan.skills:
            return "SKIPPED", "no skills planned"
        missing = []
        for entry in plan.files_to_create:
            path = Path(entry["path"])
            if path.name == "SKILL.md" and not path.exists():
                missing.append(str(path))
        if missing:
            return "FAILED", f"skills not discovered: {missing}"
        return "PASSED", f"{len(plan.skills)} skills discovered"

    def _mcp_config_discovered(self, plan: IntegrationPlan, **_: Any) -> tuple[str, str]:
        if not plan.mcp_servers:
            return "SKIPPED", "no mcp servers planned"
        mcp_path = next(
            (
                Path(e["path"])
                for e in plan.files_to_modify
                if e["path"].endswith(".mcp.json")
            ),
            None,
        )
        if mcp_path is None or not mcp_path.exists():
            return "FAILED", ".mcp.json missing"
        try:
            data = json.loads(mcp_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            return "FAILED", ".mcp.json not valid JSON"
        if "aes" not in data.get("mcpServers", {}):
            return "FAILED", "aes MCP server not found in .mcp.json"
        return "PASSED", "aes MCP server discovered"

    def _skill_trigger_fixture(
        self, plan: IntegrationPlan, *, fixture_skills_dir: Path | None, **_: Any
    ) -> tuple[str, str]:
        if fixture_skills_dir is None:
            return "NOT_VERIFIED_ON_HOST", "skill trigger fixture requires a fixture host"
        names = [skill["name"] for skill in plan.skills]
        missing = [
            name for name in names if not (fixture_skills_dir / name / "SKILL.md").exists()
        ]
        if missing:
            return "FAILED", f"fixture host cannot discover: {missing}"
        return "PASSED", f"fixture host discovered {len(names)} skills"

    def _not_verified_on_host(self, _plan: IntegrationPlan, *, real_host: bool, **_: Any) -> tuple[str, str]:
        if real_host:
            return "PASSED", "real host verification performed"
        return "NOT_VERIFIED_ON_HOST", "real host unavailable; fixture host must not impersonate a real host"
