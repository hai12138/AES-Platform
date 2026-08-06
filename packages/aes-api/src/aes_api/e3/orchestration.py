"""S13 E3 generic task orchestration.

Uses the AgentHost/ModelProvider/ProviderProfile registries and the PolicyEngine.
No brand-specific branch exists in this module.
"""

from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
import sys
import threading
import time
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any

from aes_api.e3.config import (
    DEFAULT_MODEL_REQUESTS,
    MAX_MODEL_REQUESTS,
    MIN_MODEL_REQUESTS,
    validate_budget,
)
from aes_api.e3.contracts import (
    ConnectionTestRequest,
    HostConfiguration,
    HostExecutionEvent,
    HostExecutionRequest,
    ProviderConfiguration,
    ProviderControlMode,
)
from aes_api.e3.events import (
    CATEGORY_DIFF,
    CATEGORY_HOST,
    CATEGORY_MODEL,
    CATEGORY_POLICY,
    CATEGORY_REVIEW,
    CATEGORY_SYSTEM,
    CATEGORY_TEST,
)
from aes_api.e3.policy import ExecutionPolicy, PolicyEngine
from aes_api.e3.providers import env_secret_resolver
from aes_api.e3.reviewer import ReviewerService
from aes_api.e3.registries import AgentHostRegistry, ModelProviderRegistry, ProviderProfileRegistry
from aes_api.e3.repository import E3Repository
from aes_api.e3.runtime import resolve_project_python

def _windows_hidden_flags() -> int:
    """Subprocess creation flags for a hidden window on Windows (S13 §7).

    Background Host / test / tool subprocesses must not flash a terminal
    window in the Installer/Portable build. stdout/stderr are still captured via
    pipes, cancellation still terminates the process tree, and no global
    terminal configuration is touched.
    """
    if sys.platform == "win32":
        try:
            return subprocess.CREATE_NO_WINDOW  # type: ignore[attr-defined]
        except AttributeError:
            pass
    return 0


DEFAULT_ALLOWED_FILES = ["src/aes_demo/client.py", "tests/test_client.py"]
DEFAULT_FORBIDDEN_FILES = [
    "pyproject.toml", "README.md", "TASK.md", ".aes", "CLAUDE.md", ".mcp.json", ".claude",
]


def _new_id(prefix: str) -> str:
    return f"{prefix}-" + uuid.uuid4().hex[:12].upper()


class TaskError(Exception):
    def __init__(self, code: str, message: str, status: int = 400, hint: str = "") -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status = status
        self.hint = hint


def file_hashes(root: Path) -> dict[str, str]:
    ignored = {".git", ".venv", "venv", "__pycache__", ".pytest_cache", "node_modules", "dist", "build"}
    result: dict[str, str] = {}
    for dirpath, dirnames, filenames in __import__("os").walk(root):
        dirnames[:] = [d for d in dirnames if d not in ignored]
        for name in filenames:
            path = Path(dirpath) / name
            rel = path.relative_to(root).as_posix()
            try:
                result[rel] = hashlib.sha256(path.read_bytes()).hexdigest()
            except OSError:
                continue
    return result


def _git(root: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["git", *args], cwd=str(root), capture_output=True, text=True, timeout=30,
        check=False, encoding="utf-8", errors="replace",
        creationflags=_windows_hidden_flags(),
    )


def git_baseline(root: Path) -> str:
    _git(root, "init", "-q")
    _git(root, "add", "-A")
    _git(root, "-c", "user.name=AES Lab", "-c", "user.email=aes@localhost", "commit", "-q", "-m", "aes baseline")
    proc = _git(root, "rev-parse", "HEAD")
    return proc.stdout.strip()


def git_diff(root: Path, baseline: str) -> str:
    # intent-to-add so freshly created (untracked) files appear in the diff —
    # a new-project Coding Agent creates files that were not in the baseline.
    _git(root, "add", "-N", "-A")
    return _git(root, "diff", baseline, "--").stdout


def git_diff_names(root: Path, baseline: str) -> list[str]:
    _git(root, "add", "-N", "-A")
    return [line.strip() for line in _git(root, "diff", "--name-only", baseline).stdout.splitlines() if line.strip()]


def git_reset_hard(root: Path) -> None:
    _git(root, "reset", "--hard", "HEAD", "-q")


def _top_entries(path: Path) -> set[str]:
    """Top-level entry names of a directory (used for the AES boundary scan)."""
    try:
        return {entry.name for entry in path.iterdir()}
    except OSError:
        return set()


class _EventSink:
    def __init__(self, repo: E3Repository, run_id: str) -> None:
        self.repo = repo
        self.run_id = run_id
        self.seq = 0
        self.model_request_count = 0
        self.lock = threading.Lock()

    @staticmethod
    def _aes_source(category: str) -> str:
        """Understandable origin for AES-controlled events (S13 §5).

        "host" was previously stamped on every event, which made a Coding Agent
        tool call, an AES test run and the independent Reviewer indistinguishable
        in the event stream. These labels separate the three actors:
        Coding Agent / AES 测试执行器 / 独立审查器.
        """
        if category == CATEGORY_TEST:
            return "aes-test-executor"
        if category == CATEGORY_REVIEW:
            return "aes-reviewer"
        return "aes"

    # Timeline phase per event type (S13 §6). Each AES event lands in a phase
    # the UI renders as a progress step: 计划/准备/实现/测试/审查/等待用户.
    _PHASE_BY_EVENT = {
        "round_started": "prepare", "preflight_started": "preflight",
        "preflight_passed": "preflight", "workspace_prepared": "prepare",
        "instruction_generated": "instruct", "instruction_dispatched": "instruct",
        "host_started": "implement", "tool": "implement", "assistant": "implement",
        "model_request": "implement", "budget_reached": "implement",
        "output": "implement", "host_finished": "implement",
        "tests_started": "test", "tests_completed": "test",
        "test_runtime_resolved": "test", "evidence_command": "test",
        "evidence_command_skipped": "test", "diff_generated": "test",
        "review_started": "review", "review_completed": "review",
        "waiting_approval": "wait", "budget_reached": "implement",
    }

    def emit(self, event: HostExecutionEvent, source: str = "") -> None:
        with self.lock:
            self.seq += 1
            is_model_request = event.category == CATEGORY_MODEL and event.event_type == "model_request"
            if is_model_request:
                self.model_request_count += 1
            metadata = dict(event.metadata)
            # Model-request events carry the sequence + budget usage so the UI
            # can render "模型请求 #N · 预算占用 M/B".
            if is_model_request:
                metadata["model_request_index"] = self.model_request_count
            metadata["budget_used"] = self.model_request_count
            self.repo.append_event(
                {
                    "event_id": f"ev-{self.run_id}-{self.seq}",
                    "run_id": self.run_id,
                    "sequence": self.seq,
                    "event_type": event.event_type,
                    "category": event.category,
                    "phase": event.phase or self._PHASE_BY_EVENT.get(event.event_type, ""),
                    "status": event.status,
                    "message": event.message,
                    # Direct sink emits are host (Coding Agent) output; AES
                    # events pass an explicit source via emit_aes.
                    "source": source or event.source or "coding-agent",
                    "metadata": metadata,
                }
            )

    def emit_aes(
        self, event_type: str, category: str, message: str, status: str = "", source: str = ""
    ) -> None:
        self.emit(
            HostExecutionEvent(event_type, category, status=status, message=message),
            source=source or self._aes_source(category),
        )


class OrchestrationService:
    def __init__(
        self,
        repo: E3Repository,
        host_registry: AgentHostRegistry,
        provider_registry: ModelProviderRegistry,
        profile_registry: ProviderProfileRegistry,
        data_root: Path,
        project_resolver: Any,
        redactor: Any,
        settings_lookup: Any = None,
    ) -> None:
        self.repo = repo
        self.hosts = host_registry
        self.providers = provider_registry
        self.profiles = profile_registry
        self.data_root = data_root
        self.project_resolver = project_resolver
        self.redactor = redactor
        # Callable(key) -> value for product settings (e.g. the configured
        # "python.runtime" interpreter path). Optional; packaged resolution
        # falls back to the project .venv / PATH probe when absent.
        self.settings_lookup = settings_lookup
        self.policy_engine = PolicyEngine()
        self.reviewer = ReviewerService()
        self.session_keys: dict[str, str] = {}
        self._active_runs: dict[str, dict[str, Any]] = {}

    def _resolve_secret(self, ref: str) -> str:
        return env_secret_resolver(ref, self.session_keys)

    # -------------------------------------------------------------- hosts

    def list_agent_hosts(self) -> list[dict[str, Any]]:
        return self.hosts.list()

    def detect_host(self, host_type: str) -> dict[str, Any]:
        adapter = self.hosts.get(host_type)
        result = adapter.detect()
        config = {
            "host_type": host_type,
            "configuration_ref": result.executable_path,
            "status": "INSTALLED" if result.detected else "NOT_INSTALLED",
            "capabilities_snapshot": adapter.capabilities().to_dict(),
            "payload": {"version": result.version, "message": result.message},
        }
        self.repo.upsert_host_config(config)
        return {"host_type": host_type, "detected": result.detected, "version": result.version,
                "capabilities": adapter.capabilities().to_dict()}

    def host_status(self, host_type: str) -> dict[str, Any]:
        config = self.repo.get_host_config(host_type)
        if config is None:
            return {"host_type": host_type, "configured": False}
        return {"host_type": host_type, "configured": True, **config}

    def test_host(self, host_type: str) -> dict[str, Any]:
        adapter = self.hosts.get(host_type)
        result = adapter.detect()
        return {"host_type": host_type, "success": result.detected, "version": result.version}

    # ------------------------------------------------------------ providers

    def list_providers(self) -> list[dict[str, Any]]:
        return self.providers.list()

    def list_profiles(self) -> list[dict[str, Any]]:
        return self.profiles.list()

    def provider_status(self, provider_type: str) -> dict[str, Any]:
        config = self.repo.get_provider_config(provider_type)
        if config is None:
            return {"provider_type": provider_type, "configured": False, "status": "UNCONFIGURED"}
        return {"provider_type": provider_type, "configured": True, **config}

    def save_provider_config(self, payload: dict[str, Any]) -> dict[str, Any]:
        provider_type = str(payload.get("provider_type", "openai-compatible"))
        profile_id = str(payload.get("profile_id", "custom-openai"))
        base_url = str(payload.get("base_url", "")).strip()
        model = str(payload.get("model", "")).strip()
        if not base_url or not model:
            raise TaskError("PROVIDER_CONFIG_INCOMPLETE", "请输入 Base URL 与模型 ID")
        api_key = str(payload.get("api_key", "")).strip()
        use_env = bool(payload.get("use_env_key"))
        env_var = str(payload.get("env_var", "")).strip() or "ANTHROPIC_AUTH_TOKEN"
        secret_ref = ""
        if api_key:
            secret_ref = f"session:{provider_type}"
            self.session_keys[secret_ref] = api_key
        elif use_env:
            # Generic env reference (env:<VAR>); the var name is a convention.
            secret_ref = f"env:{env_var}"
        config = {
            "provider_type": provider_type,
            "profile_id": profile_id,
            "base_url": base_url,
            "model": model,
            "secret_ref": secret_ref,
            "request_timeout": int(payload.get("request_timeout", 30)),
            "status": "CONFIGURED" if secret_ref else "MISSING_KEY",
        }
        self.repo.upsert_provider_config(config)
        return self.provider_status(provider_type)

    def remove_provider_config(self, provider_type: str) -> dict[str, Any]:
        self.repo.delete_provider_config(provider_type)
        return {"provider_type": provider_type, "removed": True}

    def test_provider_connection(self, provider_type: str = "openai-compatible") -> dict[str, Any]:
        config = self.repo.get_provider_config(provider_type)
        if config is None:
            raise TaskError("PROVIDER_NOT_CONFIGURED", "请先配置 Provider")
        adapter = self.providers.get(provider_type)
        request = ConnectionTestRequest(
            base_url=config["base_url"],
            model=config["model"],
            secret_ref=config.get("secret_ref", ""),
            api_key=self._resolve_secret(config.get("secret_ref", "")),
            request_timeout=config.get("request_timeout", 30),
        )
        result = adapter.test_connection(request)
        return result.__dict__

    # ----------------------------------------------------- model connections

    @staticmethod
    def _mask_ref(secret_ref: str) -> str:
        if not secret_ref:
            return ""
        if secret_ref.startswith("env:"):
            return f"环境变量 {secret_ref[4:]}"
        if secret_ref.startswith("session:"):
            return "本会话密钥（已保存，界面不显示明文）"
        return "已配置（不显示明文）"

    def list_model_connections(self) -> list[dict[str, Any]]:
        return self.repo.list_provider_connections()

    def _connection_or_404(self, connection_id: str) -> dict[str, Any]:
        connection = self.repo.get_provider_connection(connection_id)
        if connection is None:
            raise TaskError("CONNECTION_NOT_FOUND", "模型服务连接不存在", status=404)
        return connection

    def _connection_status(
        self, provider_type: str, base_url: str, model: str, secret_ref: str
    ) -> str:
        if not base_url or not model:
            return "UNCONFIGURED"
        if provider_type != "deterministic" and not secret_ref:
            return "MISSING_KEY"
        return "CONFIGURED"

    def create_model_connection(self, payload: dict[str, Any]) -> dict[str, Any]:
        name = str(payload.get("name", "")).strip()
        provider_type = str(payload.get("provider_type", "openai-compatible")).strip()
        if not name:
            raise TaskError("CONNECTION_INCOMPLETE", "请输入连接名称")
        if not self.providers.has(provider_type):
            raise TaskError("CONNECTION_UNKNOWN_PROVIDER", f"未知 Provider: {provider_type}")
        base_url = str(payload.get("base_url", "")).strip()
        model = str(payload.get("model", "")).strip()
        api_key = str(payload.get("api_key", "")).strip()
        use_env = bool(payload.get("use_env_key"))
        env_var = str(payload.get("env_var", "")).strip() or "ANTHROPIC_AUTH_TOKEN"
        cid = _new_id("CONN")
        secret_ref = str(payload.get("secret_ref", "")).strip()
        if api_key:
            secret_ref = f"session:{cid}"
            self.session_keys[secret_ref] = api_key
        elif use_env and not secret_ref:
            secret_ref = f"env:{env_var}"
        connection = {
            "connection_id": cid,
            "name": name,
            "provider_type": provider_type,
            "profile_id": str(payload.get("profile_id", "")).strip(),
            "base_url": base_url,
            "model": model,
            "secret_ref": secret_ref,
            "request_timeout": int(payload.get("request_timeout", 30)),
            "status": self._connection_status(provider_type, base_url, model, secret_ref),
            "enabled": bool(payload.get("enabled", True)),
            "is_default": bool(payload.get("is_default", False)),
            "purpose": str(payload.get("purpose", "any")).strip() or "any",
            "allow_untested": bool(payload.get("allow_untested", False)),
            "last_test_result": {},
        }
        if connection["is_default"]:
            self._clear_default_connection(connection["connection_id"])
        self.repo.save_provider_connection(connection)
        return self.get_model_connection(cid)

    def get_model_connection(self, connection_id: str) -> dict[str, Any]:
        return self._connection_or_404(connection_id)

    def update_model_connection(self, connection_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        connection = self._connection_or_404(connection_id)
        for key in ("name", "provider_type", "profile_id", "base_url", "model",
                    "request_timeout", "purpose", "enabled", "is_default", "allow_untested"):
            if key in payload:
                connection[key] = payload[key]
        # Secret re-fill: only when the caller supplies a new key (masked in
        # the UI; the stored value is always a reference, never plaintext).
        api_key = str(payload.get("api_key", "")).strip()
        if api_key:
            connection["secret_ref"] = f"session:{connection_id}"
            self.session_keys[connection["secret_ref"]] = api_key
        elif payload.get("clear_secret"):
            connection["secret_ref"] = ""
        elif "secret_ref" in payload:
            connection["secret_ref"] = str(payload.get("secret_ref", "")).strip()
        connection["status"] = self._connection_status(
            connection["provider_type"], connection["base_url"], connection["model"], connection["secret_ref"]
        )
        if payload.get("is_default"):
            self._clear_default_connection(connection_id)
        self.repo.save_provider_connection(connection)
        return self.get_model_connection(connection_id)

    def copy_model_connection(self, connection_id: str) -> dict[str, Any]:
        connection = self._connection_or_404(connection_id)
        clone = {k: v for k, v in connection.items() if k != "connection_id"}
        clone["name"] = f"{connection['name']}（副本）"
        clone["is_default"] = False
        clone["last_test_result"] = {}
        new_id = _new_id("CONN")
        clone["connection_id"] = new_id
        # Session refs stay valid in memory; a fresh session ref for the clone
        # would lose the key, so keep pointing at the same reference.
        self.repo.save_provider_connection(clone)
        return self.get_model_connection(new_id)

    def delete_model_connection(self, connection_id: str) -> dict[str, Any]:
        connection = self._connection_or_404(connection_id)
        references = self.repo.list_execution_profiles(provider_connection_id=connection_id)
        if references:
            names = "、".join(p["name"] for p in references[:5])
            raise TaskError(
                "CONNECTION_REFERENCED",
                f"该模型服务连接被 {len(references)} 个执行方案引用（{names}），无法删除",
                hint="请先在这些执行方案中改用其他连接或 Host 自行管理模型，再删除此连接。",
                status=409,
            )
        self.repo.delete_provider_connection(connection_id)
        return {"connection_id": connection_id, "removed": True}

    def _clear_default_connection(self, keep_connection_id: str) -> None:
        for row in self.repo.list_provider_connections():
            if row["connection_id"] != keep_connection_id and row.get("is_default"):
                self.repo.save_provider_connection({**row, "is_default": False})

    def set_default_connection(self, connection_id: str) -> dict[str, Any]:
        self._connection_or_404(connection_id)
        self._clear_default_connection(connection_id)
        connection = self._connection_or_404(connection_id)
        connection["is_default"] = True
        self.repo.save_provider_connection(connection)
        return self.get_model_connection(connection_id)

    def set_connection_enabled(self, connection_id: str, enabled: bool) -> dict[str, Any]:
        connection = self._connection_or_404(connection_id)
        connection["enabled"] = bool(enabled)
        self.repo.save_provider_connection(connection)
        return self.get_model_connection(connection_id)

    def test_model_connection(self, connection_id: str) -> dict[str, Any]:
        connection = self._connection_or_404(connection_id)
        if not connection.get("base_url") or not connection.get("model"):
            raise TaskError("CONNECTION_INCOMPLETE", "请先填写服务地址与模型名称")
        adapter = self.providers.get(connection["provider_type"])
        request = ConnectionTestRequest(
            base_url=connection["base_url"],
            model=connection["model"],
            secret_ref=connection.get("secret_ref", ""),
            api_key=self._resolve_secret(connection.get("secret_ref", "")),
            request_timeout=connection.get("request_timeout", 30),
        )
        result = adapter.test_connection(request)
        connection["last_test_result"] = result.__dict__
        self.repo.save_provider_connection(connection)
        return result.__dict__

    def connection_references(self, connection_id: str) -> dict[str, Any]:
        connection = self._connection_or_404(connection_id)
        return {
            "connection": connection,
            "execution_profiles": self.repo.list_execution_profiles(provider_connection_id=connection_id),
        }

    def planning_model_status(self) -> dict[str, Any]:
        """AES 规划模型可用性诊断 (S13 §4). The Planning model generates the
        architecture proposal; this reports whether one is usable BEFORE the
        user asks for a natural-language project, so AES never silently
        degrades to the template.
        """
        connections = self.repo.list_provider_connections()
        candidates = [
            c for c in connections
            if c.get("enabled") and c.get("purpose") in ("planning", "any")
        ]
        # A deterministic connection is offline/replay-only (not a real LLM) and
        # cannot produce an architecture, so it never counts as a usable
        # planning model.
        usable = next(
            (c for c in candidates
             if c.get("status") == "CONFIGURED" and c.get("provider_type") != "deterministic"),
            None,
        )
        failed = [
            {"connection_id": c["connection_id"], "name": c["name"], "status": c["status"]}
            for c in candidates if c.get("status") != "CONFIGURED"
        ]
        legacy_usable = any(
            c.get("status") == "CONFIGURED" for c in self.repo.list_provider_configs()
        )
        if usable is not None or legacy_usable:
            return {
                "available": True,
                "connection": usable,
                "reason": "已配置可用的模型服务，将用于生成架构方案。",
                "failed_connections": failed,
                "recommended_actions": [],
            }
        return {
            "available": False,
            "connection": None,
            "reason": (
                "当前未配置可用的 AES 规划模型。\n"
                "这不代表 Coding Agent 无法使用模型。\n"
                "你可以：\n"
                "1. 前往模型服务配置并测试；\n"
                "2. 明确选择使用内置模板；\n"
                "3. 取消生成。"
            ),
            "failed_connections": failed,
            "recommended_actions": [
                "前往「模型服务」页面新建一个 OpenAI 兼容连接并测试",
                "或在创建项目时明确选择使用内置模板",
            ],
        }

    def effective_model_source(self, profile_id: str) -> dict[str, Any]:
        """最终生效配置预览 (S13 §3): what actually takes effect when a task
        runs under this execution profile, derived from the control mode.
        """
        profile = self.repo.get_execution_profile(profile_id)
        if profile is None:
            raise TaskError("PROFILE_NOT_FOUND", "执行方案不存在", status=404)
        mode = profile.get("provider_control_mode", "HOST_MANAGED")
        mode_labels = {
            "AES_MANAGED": "AES 指定模型服务",
            "HOST_MANAGED": "Host 自行管理模型（模型由 Coding Agent 执行器管理）",
            "HOST_FIXED": "Host 固定模型（AES 无法修改）",
            "UNSUPPORTED": "不受支持",
        }
        preview = {
            "profile_id": profile_id,
            "name": profile["name"],
            "host_type": profile["host_type"],
            "host_capabilities": self.hosts.get(profile["host_type"]).capabilities().to_dict(),
            "provider_control_mode": mode,
            "mode_label": mode_labels.get(mode, mode),
            "model_source": (
                "Coding Agent 执行器管理" if mode == "HOST_MANAGED"
                else ("AES 指定模型服务" if mode == "AES_MANAGED" else "Host 固定模型（AES 无法修改）")
            ),
            "connection_name": "",
            "connection_id": profile.get("provider_connection_id", ""),
            "provider_type": profile.get("provider_type", ""),
            "provider_profile": profile.get("provider_profile", ""),
            "model": profile.get("model", ""),
            "base_url": "",
            "secret_masked": "",
            "max_model_requests": profile.get("max_model_requests", 20),
            "allow_paid_overage": profile.get("allow_paid_overage", False),
            # Fields that are meaningless for the mode are flagged so the UI can
            # hide/disable them (never let users believe they always apply).
            "applies_fields": ["provider_type", "provider_profile", "provider_connection_id", "model"]
            if mode == "AES_MANAGED"
            else (["model"] if mode == "HOST_FIXED" else []),
        }
        if mode != "HOST_MANAGED":
            conn = None
            conn_id = profile.get("provider_connection_id", "")
            if conn_id:
                conn = self.repo.get_provider_connection(conn_id)
            if conn is not None:
                preview["connection_name"] = conn["name"]
                preview["provider_type"] = preview["provider_type"] or conn["provider_type"]
                preview["provider_profile"] = preview["provider_profile"] or conn.get("profile_id", "")
                preview["model"] = preview["model"] or conn.get("model", "")
                preview["base_url"] = conn.get("base_url", "")
                preview["secret_masked"] = self._mask_ref(conn.get("secret_ref", ""))
            elif profile.get("provider_type"):
                config = self.repo.get_provider_config(profile["provider_type"])
                if config:
                    preview["model"] = preview["model"] or config.get("model", "")
                    preview["base_url"] = config.get("base_url", "")
                    preview["secret_masked"] = self._mask_ref(config.get("secret_ref", ""))
        return preview

    # --------------------------------------------------- execution profiles

    def create_execution_profile(self, payload: dict[str, Any]) -> dict[str, Any]:
        name = str(payload.get("name", "")).strip()
        host_type = str(payload.get("host_type", "")).strip()
        if not name or not host_type:
            raise TaskError("PROFILE_INCOMPLETE", "名称与 Host 必填")
        if not self.hosts.has(host_type):
            raise TaskError("PROFILE_UNKNOWN_HOST", f"未知 Host: {host_type}")
        provider_type = str(payload.get("provider_type", "")).strip()
        provider_profile = str(payload.get("provider_profile", "")).strip()
        provider_connection_id = str(payload.get("provider_connection_id", "")).strip()
        model = str(payload.get("model", "")).strip()
        # Pinning a model-service connection is the AES_MANAGED way to specify
        # the exact model service (address + model + secret reference). It
        # resolves/overrides the loose provider_type/profile fields.
        if provider_connection_id:
            connection = self.repo.get_provider_connection(provider_connection_id)
            if connection is None:
                raise TaskError("PROFILE_UNKNOWN_CONNECTION", f"未知模型服务连接: {provider_connection_id}")
            provider_type = provider_type or connection["provider_type"]
            provider_profile = provider_profile or connection.get("profile_id", "")
            model = model or connection.get("model", "")
        if provider_type and not self.providers.has(provider_type):
            raise TaskError("PROFILE_UNKNOWN_PROVIDER", f"未知 Provider: {provider_type}")
        if provider_profile and not self.profiles.has(provider_profile):
            raise TaskError("PROFILE_UNKNOWN_PROFILE", f"未知 Profile: {provider_profile}")

        caps = self.hosts.get(host_type).capabilities()
        if provider_type and not caps.provider_selection:
            mode = ProviderControlMode.HOST_FIXED
        elif provider_type:
            mode = ProviderControlMode.AES_MANAGED
        else:
            mode = ProviderControlMode.HOST_MANAGED

        budget = int(payload.get("max_model_requests", DEFAULT_MODEL_REQUESTS))
        budget_error = validate_budget(budget)
        if budget_error:
            raise TaskError("PROFILE_BUDGET_INVALID", budget_error, status=400)

        profile = {
            "profile_id": _new_id("XPR"),
            "name": name,
            "host_type": host_type,
            "provider_type": provider_type,
            "provider_profile": provider_profile,
            "provider_connection_id": provider_connection_id,
            "model": model,
            "provider_control_mode": mode.value,
            "max_model_requests": budget,
            "allow_paid_overage": bool(payload.get("allow_paid_overage", False)),
            "enabled": bool(payload.get("enabled", True)),
            "version": 1,
            "policy": payload.get("policy", {}),
        }
        self.repo.save_execution_profile(profile)
        return self.repo.get_execution_profile(profile["profile_id"])

    def list_execution_profiles(self) -> list[dict[str, Any]]:
        return self.repo.list_execution_profiles()

    # ------------------------------------------------- profile lifecycle (0020)

    def update_execution_profile(self, profile_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        profile = self.repo.get_execution_profile(profile_id)
        if profile is None:
            raise TaskError("PROFILE_NOT_FOUND", "执行方案不存在", status=404)
        updates: dict[str, Any] = {}
        if "name" in payload:
            name = str(payload["name"]).strip()
            if not name:
                raise TaskError("PROFILE_INCOMPLETE", "名称不能为空")
            updates["name"] = name
        if "model" in payload:
            updates["model"] = str(payload["model"]).strip()
        if "provider_connection_id" in payload:
            updates["provider_connection_id"] = str(payload["provider_connection_id"]).strip()
        if "provider_type" in payload:
            updates["provider_type"] = str(payload["provider_type"]).strip()
        if "allow_paid_overage" in payload:
            updates["allow_paid_overage"] = bool(payload["allow_paid_overage"])
        if "max_model_requests" in payload:
            budget = int(payload["max_model_requests"])
            budget_error = validate_budget(budget)
            if budget_error:
                raise TaskError("PROFILE_BUDGET_INVALID", budget_error, status=400)
            updates["max_model_requests"] = budget
        if "enabled" in payload:
            updates["enabled"] = bool(payload["enabled"])
        if not updates:
            return self.repo.get_execution_profile(profile_id)
        # Editing a profile referenced by tasks must warn (the UI shows the
        # impact); the snapshot on those tasks stays frozen regardless.
        referencing = self.repo.list_tasks_using_profile(profile_id)
        updated = self.repo.update_execution_profile(profile_id, updates)
        if updated is None:
            raise TaskError("PROFILE_NOT_FOUND", "执行方案不存在", status=404)
        updated["referenced_by_tasks"] = [t["task_id"] for t in referencing]
        return updated

    def copy_execution_profile(self, profile_id: str) -> dict[str, Any]:
        profile = self.repo.get_execution_profile(profile_id)
        if profile is None:
            raise TaskError("PROFILE_NOT_FOUND", "执行方案不存在", status=404)
        clone = {k: v for k, v in profile.items() if k not in ("profile_id", "version",
                                                                "updated_at", "policy")}
        clone["profile_id"] = _new_id("XPR")
        clone["name"] = f"{profile['name']}（副本）"
        clone["version"] = 1
        clone["enabled"] = profile.get("enabled", True)
        self.repo.save_execution_profile(clone)
        return self.repo.get_execution_profile(clone["profile_id"])

    def set_profile_enabled(self, profile_id: str, enabled: bool) -> dict[str, Any]:
        profile = self.repo.get_execution_profile(profile_id)
        if profile is None:
            raise TaskError("PROFILE_NOT_FOUND", "执行方案不存在", status=404)
        updated = self.repo.update_execution_profile(profile_id, {"enabled": bool(enabled)})
        return updated

    def delete_execution_profile(self, profile_id: str) -> dict[str, Any]:
        profile = self.repo.get_execution_profile(profile_id)
        if profile is None:
            raise TaskError("PROFILE_NOT_FOUND", "执行方案不存在", status=404)
        referencing = self.repo.list_tasks_using_profile(profile_id)
        if referencing:
            raise TaskError(
                "PROFILE_REFERENCED_BY_TASKS",
                f"该执行方案被 {len(referencing)} 个任务引用，无法删除",
                hint="可先作废或归档引用它的任务，或编辑方案（不影响已固化的快照）。",
                status=409,
            )
        self.repo.delete_execution_profile(profile_id)
        return {"profile_id": profile_id, "removed": True}

    def profile_references(self, profile_id: str) -> dict[str, Any]:
        profile = self.repo.get_execution_profile(profile_id)
        if profile is None:
            raise TaskError("PROFILE_NOT_FOUND", "执行方案不存在", status=404)
        return {
            "profile": profile,
            "referenced_by_tasks": self.repo.list_tasks_using_profile(profile_id),
            "effective": self.effective_model_source(profile_id),
        }

    # ---------------------------------------------------------------- tasks

    def create_task(
        self,
        project_id: str,
        title: str,
        goal: str,
        *,
        files_allowed: list[str] | None = None,
        files_forbidden: list[str] | None = None,
        test_command: str = "",
        acceptance_criteria: list[str] | None = None,
        max_rounds: int = 3,
    ) -> dict[str, Any]:
        if not project_id or not title or not goal:
            raise TaskError("TASK_INCOMPLETE", "项目、标题与目标必填")
        task = {
            "task_id": _new_id("TASK"),
            "project_id": project_id,
            "title": title,
            "goal": goal,
            "status": "DRAFT",
            "files_allowed": files_allowed or DEFAULT_ALLOWED_FILES,
            "files_forbidden": files_forbidden or DEFAULT_FORBIDDEN_FILES,
            "test_command": test_command or "pytest tests -q",
            "acceptance_criteria": acceptance_criteria or [],
            "max_rounds": int(max_rounds or 3),
        }
        self.repo.create_task(task)
        return self.get_task(task["task_id"])

    def get_task(self, task_id: str) -> dict[str, Any]:
        task = self.repo.get_task(task_id)
        if task is None:
            raise TaskError("TASK_NOT_FOUND", "任务不存在", status=404)
        plan = self.repo.get_plan(f"plan-{task_id}")
        runs = self.repo.list_runs(task_id)
        # File scope / test command chosen at creation take priority; the plan
        # (when present) carries the approved scope; defaults as last resort.
        files_allowed = (
            task.get("files_allowed") or plan["files_allowed"]
            if plan
            else task.get("files_allowed") or DEFAULT_ALLOWED_FILES
        )
        files_forbidden = (
            task.get("files_forbidden") or plan["files_forbidden"]
            if plan
            else task.get("files_forbidden") or DEFAULT_FORBIDDEN_FILES
        )
        test_command = (
            task.get("test_command") or plan["test_command"]
            if plan
            else task.get("test_command") or "pytest tests -q"
        )
        return {
            **task,
            "plan": plan,
            "runs": runs,
            "files_allowed": files_allowed,
            "files_forbidden": files_forbidden,
            "test_command": test_command,
        }

    def list_tasks(self, project_id: str = "") -> list[dict[str, Any]]:
        return self.repo.list_tasks(project_id)

    def _task_rounds(self, task_id: str) -> int:
        return len(self.repo.list_runs(task_id))

    def generate_plan(self, task_id: str, execution_profile_id: str = "") -> dict[str, Any]:
        task = self.repo.get_task(task_id)
        if task is None:
            raise TaskError("TASK_NOT_FOUND", "任务不存在", status=404)
        profile = self.repo.get_execution_profile(execution_profile_id) if execution_profile_id else None
        max_requests = profile["max_model_requests"] if profile else DEFAULT_MODEL_REQUESTS
        # Scope chosen at task creation is authoritative for the plan.
        files_allowed = task.get("files_allowed") or DEFAULT_ALLOWED_FILES
        files_forbidden = task.get("files_forbidden") or DEFAULT_FORBIDDEN_FILES
        test_command = task.get("test_command") or "pytest tests -q"
        acceptance = task.get("acceptance_criteria") or []
        max_rounds = int(task.get("max_rounds") or 3)
        # New-project creation (whole tree) executes in place in the approved
        # directory; normal tasks run in an isolated fixture copy.
        execution_mode = "in_place" if "**" in files_allowed else "fixture"
        plan = {
            "plan_id": f"plan-{task_id}",
            "task_id": task_id,
            "goal": task["goal"],
            "assumptions": [
                "任务在受控目录执行" if execution_mode == "in_place" else "任务在专用 Fixture 工作区执行",
                "只修改允许文件，越界立即终止",
                "测试离线运行",
            ],
            "steps": [
                "建立 baseline 并启动 Agent Host 执行",
                "实时监控文件范围、命令与模型预算",
                "生成 Diff 并运行客观测试",
                "独立 Reviewer 基于证据审查验收标准",
                "未通过则自动生成下一轮修复任务",
            ],
            "files_allowed": files_allowed,
            "files_forbidden": files_forbidden,
            "test_command": test_command,
            "risk_level": "MEDIUM",
            "estimated_model_requests": max_requests,
            "rollback_strategy": "git reset --hard baseline",
            "policy": {
                "acceptance_criteria": acceptance,
                "max_rounds": max_rounds,
                "execution_mode": execution_mode,
                "allow_git_commit": False,
                "allow_git_push": False,
                "allow_global_config_change": False,
                "allow_network": False,
            },
            "status": "DRAFT",
        }
        self.repo.save_plan(plan)
        self.repo.update_task_status(task_id, "PLAN_REVIEW_REQUIRED")
        return plan

    def approve_plan(self, task_id: str, plan_id: str) -> dict[str, Any]:
        plan = self.repo.get_plan(plan_id)
        if plan is None or plan["task_id"] != task_id:
            raise TaskError("PLAN_NOT_FOUND", "计划不存在", status=404)
        if plan["estimated_model_requests"] > MAX_MODEL_REQUESTS:
            raise TaskError(
                "PLAN_BUDGET_EXCEEDED",
                f"模型请求预算不能超过 {MAX_MODEL_REQUESTS}（统一预算规则）",
            )
        self.repo.approve_plan(plan_id)
        self.repo.update_task_status(task_id, "READY")
        return self.repo.get_plan(plan_id)

    # ----------------------------------------------------------------- run

    # ------------------------------------------------------------- supervisor

    def start_run(self, task_id: str, execution_profile_id: str, host_kind: str = "command") -> dict[str, Any]:
        """Start a supervised execution round.

        The Coding Agent never decides completion: AES runs the agent, enforces
        policy, runs objective tests, dispatches an independent Reviewer and only
        marks WAITING_APPROVAL when every acceptance criterion passes. Review
        failures auto-generate repair rounds up to max_rounds.
        """
        task = self.repo.get_task(task_id)
        if task is None:
            raise TaskError("TASK_NOT_FOUND", "任务不存在", status=404)
        plan = self.repo.get_plan(f"plan-{task_id}")
        if plan is None or plan["status"] != "APPROVED":
            raise TaskError("PLAN_NOT_APPROVED", "计划尚未批准，禁止执行", status=409)

        profile = self.repo.get_execution_profile(execution_profile_id) if execution_profile_id else None
        host_type = (profile or {}).get("host_type", host_kind)

        source = Path(self.project_resolver(task["project_id"]))
        max_rounds = int((plan.get("policy") or {}).get("max_rounds") or task.get("max_rounds") or 3)
        round_no = self._task_rounds(task_id) + 1
        if round_no > max_rounds:
            self.repo.update_task_status(task_id, "NEEDS_REPAIR")
            raise TaskError(
                "MAX_ROUNDS_REACHED",
                f"已达到最大修复轮次（{max_rounds}），暂停执行，请人工决策",
                status=409,
            )

        # Preflight (S13 §2): validate everything BEFORE a RUNNING run exists.
        # A preflight failure never creates a run — the task lands in a terminal
        # FAILED_PRECHECK / FAILED_CONFIGURATION state with an actionable error.
        checks, errors = self._preflight(task, plan, profile, host_type)
        if errors:
            reason = "；".join(errors)
            if any("执行方案" in e or "Host" in e or "模型" in e or "预算" in e for e in errors):
                state = "FAILED_CONFIGURATION"
            else:
                state = "FAILED_PRECHECK"
            self.repo.update_task_status(task_id, state)
            raise TaskError(
                "PREFLIGHT_FAILED",
                f"启动前检查未通过：{reason}",
                hint="请修正执行方案 / 模型连接 / 预算 / 文件范围 / 测试命令后重试。",
                status=409,
            )

        adapter = self.hosts.get(host_type)
        run = self._new_run(task, plan, round_no, profile, source, preflight=checks)
        self.repo.update_task_status(task_id, "RUNNING")
        cancel_event = threading.Event()
        handle = {"cancel_event": cancel_event, "thread": None}
        self._active_runs[run["run_id"]] = handle

        def work() -> None:
            try:
                self._supervisor_loop(task, plan, run["run_id"], adapter, profile, source, max_rounds, cancel_event)
            except Exception as exc:  # noqa: BLE001 - never leave a task hanging
                existing = self.repo.get_run(run["run_id"]) or {}
                payload = dict(existing.get("payload") or {})
                payload["error"] = str(exc)
                self.repo.save_run({"run_id": run["run_id"], "status": "FAILED", "payload": payload})
                self.repo.update_task_status(task_id, "FAILED")
            finally:
                self._active_runs.pop(run["run_id"], None)

        thread = threading.Thread(target=work, name=f"e3-supervisor-{task_id}", daemon=True)
        handle["thread"] = thread
        thread.start()
        return self.get_run(run["run_id"])

    def _new_run(
        self,
        task: dict[str, Any],
        plan: dict[str, Any],
        round_no: int,
        profile: dict[str, Any] | None,
        source: Path,
        *,
        goal: str = "",
        repair_evidence: list[dict[str, Any]] | None = None,
        preflight: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        policy = plan.get("policy") or {}
        execution_mode = policy.get("execution_mode", "fixture")
        if execution_mode == "in_place":
            working_dir = source
        else:
            fixture = self.data_root / "e3-tasks" / task["task_id"]
            if not fixture.exists():
                fixture = self._prepare_fixture(task["task_id"], source)
            working_dir = fixture
        run_id = _new_id("RUN")
        # Freeze the FULL execution-profile configuration (0020): later edits to
        # the profile never change this running/historical task — new tasks use
        # the new version.
        snapshot = dict(profile or {})
        snapshot["profile_id"] = (profile or {}).get("profile_id", "")
        snapshot["_frozen_at"] = datetime.now().astimezone().replace(tzinfo=None).isoformat()
        run = {
            "run_id": run_id,
            "task_id": task["task_id"],
            "plan_id": plan["plan_id"],
            "status": "RUNNING",
            "project_path": str(working_dir),
            "host_type": (profile or {}).get("host_type", "command"),
            "provider_type": (profile or {}).get("provider_type", ""),
            "provider_profile": (profile or {}).get("provider_profile", ""),
            "provider_control_mode": (profile or {}).get("provider_control_mode", "HOST_MANAGED"),
            "requested_model": (profile or {}).get("model", ""),
            "profile_snapshot": snapshot,
            "preflight": preflight or [],
            "started_at": datetime.now().astimezone().replace(tzinfo=None),
            "payload": {
                "round": round_no,
                "goal": goal or plan["goal"],
                "repair": repair_evidence is not None,
                "repair_evidence": repair_evidence or [],
            },
        }
        self.repo.save_run(run)
        return run

    def _preflight(
        self,
        task: dict[str, Any],
        plan: dict[str, Any],
        profile: dict[str, Any] | None,
        host_type: str,
    ) -> tuple[list[dict[str, Any]], list[str]]:
        """Preflight validation (S13 §2). Returns (checks, errors). On any error
        the task is NOT started — no RUNNING run is created."""
        checks: list[dict[str, Any]] = []
        errors: list[str] = []

        def check(name: str, ok: bool, detail: str) -> None:
            checks.append({"name": name, "passed": ok, "detail": detail})
            if not ok:
                errors.append(f"{name}：{detail}")

        profile_provided = profile is not None
        if profile_provided:
            # An explicit execution profile must exist and be enabled.
            check("执行方案存在且启用",
                  profile.get("enabled", True),
                  "执行方案已禁用" if not profile.get("enabled", True) else "OK")
        else:
            check("执行方案存在且启用", True, "未指定执行方案（使用默认执行器路径）")
        if profile is None:
            # Default host path still needs a real host kind.
            check("Host 可用", self.hosts.has(host_type), f"未知 Host: {host_type}")
            budget = DEFAULT_MODEL_REQUESTS
        else:
            check("Host 可用", self.hosts.has(profile.get("host_type", host_type)),
                  f"未知 Host: {profile.get('host_type', host_type)}")
            budget = int(profile.get("max_model_requests", DEFAULT_MODEL_REQUESTS))

        check("预算合法", validate_budget(budget) is None, f"预算 {budget}（上限 {MAX_MODEL_REQUESTS}）")

        # Model configuration validity (AES_MANAGED only; HOST_MANAGED skips).
        mode = (profile or {}).get("provider_control_mode", "HOST_MANAGED")
        provider_type = (profile or {}).get("provider_type", "")
        model_ok = True
        model_detail = "Host 自行管理模型（无需校验）"
        if mode == "AES_MANAGED":
            conn = None
            conn_id = (profile or {}).get("provider_connection_id", "")
            if conn_id:
                conn = self.repo.get_provider_connection(conn_id)
            if conn is not None:
                model_ok = conn.get("enabled", True) and conn.get("status") == "CONFIGURED"
                model_detail = f"连接 {conn.get('name')} 状态={conn.get('status')} 启用={conn.get('enabled', True)}"
            elif provider_type == "deterministic":
                # Deterministic is an offline, local provider — no external
                # model service is required.
                model_ok = True
                model_detail = "确定性（离线）Provider：无需外部模型服务"
            elif provider_type:
                config = self.repo.get_provider_config(provider_type)
                model_ok = config is not None and config.get("status") == "CONFIGURED"
                model_detail = f"Provider 配置状态={config.get('status') if config else '未配置'}"
            else:
                model_ok = False
                model_detail = "AES_MANAGED 但未指定模型服务连接或 Provider"
        check("模型配置有效", model_ok, model_detail)

        files_allowed = plan.get("files_allowed") or task.get("files_allowed") or []
        files_forbidden = plan.get("files_forbidden") or task.get("files_forbidden") or []
        check("文件范围合法", bool(files_allowed) and isinstance(files_allowed, list),
              f"允许文件：{len(files_allowed)} 项")
        check("禁止文件声明", bool(files_forbidden), f"禁止文件：{len(files_forbidden)} 项")

        test_command = plan.get("test_command") or task.get("test_command") or ""
        check("测试命令合法", bool(test_command.strip()), f"测试命令：{test_command or '未指定'}")

        policy = plan.get("policy") or {}
        check("权限合法（禁止 commit/push）",
              not policy.get("allow_git_commit", False) and not policy.get("allow_git_push", False),
              f"commit={policy.get('allow_git_commit', False)} push={policy.get('allow_git_push', False)}")
        return checks, errors

    def _supervisor_loop(
        self,
        task: dict[str, Any],
        plan: dict[str, Any],
        first_run_id: str,
        adapter: Any,
        profile: dict[str, Any] | None,
        source: Path,
        max_rounds: int,
        cancel_event: threading.Event,
    ) -> None:
        current_run_id = first_run_id
        for round_no in range(1, max_rounds + 1):
            run = self.repo.get_run(current_run_id)
            if run is None:
                break
            goal = (run["payload"] or {}).get("goal") or plan["goal"]
            outcome = self._execute_round(
                current_run_id, task, plan, adapter, profile, source, round_no, goal, cancel_event
            )
            status = outcome["status"]
            if status == "COMPLETED":
                # All acceptance criteria passed; user final approval is required.
                self.repo.update_task_status(task["task_id"], "WAITING_APPROVAL")
                return
            if status in ("POLICY_VIOLATION", "CANCELLED", "FAILED"):
                # Hard governance breach or user/host termination: pause.
                self.repo.update_task_status(task["task_id"], status)
                return
            if round_no >= max_rounds:
                # No rounds left: pause and request a human decision.
                self.repo.update_task_status(task["task_id"], "NEEDS_REPAIR")
                return
            evidence = outcome.get("evidence") or []
            if status == "BUDGET_EXHAUSTED":
                # Per-round model budget exhausted mid-work: a fresh continuation
                # round (own per-round budget) resumes from the current state.
                continue_goal = self._build_continuation_goal(task, plan, round_no + 1)
                next_run = self._new_run(
                    task, plan, round_no + 1, profile, source,
                    goal=continue_goal, repair_evidence=evidence,
                )
                self.repo.update_task_status(task["task_id"], "NEEDS_REPAIR")
                current_run_id = next_run["run_id"]
                continue
            # status == REVIEW_FAILED -> specific repair round with evidence.
            repair_goal = self._build_repair_goal(task, plan, evidence, round_no + 1)
            next_run = self._new_run(
                task, plan, round_no + 1, profile, source,
                goal=repair_goal, repair_evidence=evidence,
            )
            self.repo.update_task_status(task["task_id"], "NEEDS_REPAIR")
            current_run_id = next_run["run_id"]

    @staticmethod
    def _acceptance_text(criteria: list[Any]) -> str:
        parts: list[str] = []
        for raw in criteria or []:
            if isinstance(raw, dict):
                parts.append(str(raw.get("criterion") or raw.get("text") or "").strip())
            else:
                parts.append(str(raw).strip())
        return "; ".join(p for p in parts if p)

    def _build_repair_goal(self, task: dict[str, Any], plan: dict[str, Any], evidence: list[dict[str, Any]], round_no: int) -> str:
        failed = [e for e in evidence if not e.get("passed")]
        failed_text = "; ".join(str(e.get("criterion", "")) for e in failed) or "验收未通过"
        scope = ", ".join(plan["files_allowed"]) or "项目目录"
        acceptance = self._acceptance_text((plan.get("policy") or {}).get("acceptance_criteria") or []) or "按原计划"
        return (
            f"第 {round_no} 轮修复：上一轮未通过独立验收审查。\n"
            f"失败验收项：{failed_text}\n"
            f"允许修改范围：{scope}（禁止修改 .aes/ 控制文件）\n"
            f"验收标准：{acceptance}\n"
            "请修复上述问题并确保测试命令退出码为 0。禁止 git commit / git push。"
        )

    def _build_continuation_goal(self, task: dict[str, Any], plan: dict[str, Any], round_no: int) -> str:
        acceptance = self._acceptance_text((plan.get("policy") or {}).get("acceptance_criteria") or []) or "按原计划"
        return (
            f"第 {round_no} 轮：上一轮因模型请求预算达到上限而暂停，项目文件在目录中已创建了一部分。"
            "请基于当前目录状态继续完成剩余工作（不要重新创建已存在的文件），直至满足全部验收标准。\n"
            f"验收标准：{acceptance}\n"
            "确保测试命令退出码为 0。禁止修改 .aes/ 控制文件，禁止 git commit / git push。"
        )

    def _execute_round(
        self,
        run_id: str,
        task: dict[str, Any],
        plan: dict[str, Any],
        adapter: Any,
        profile: dict[str, Any] | None,
        source: Path,
        round_no: int,
        goal: str,
        cancel_event: threading.Event,
    ) -> dict[str, Any]:
        repo = self.repo
        sink = _EventSink(repo, run_id)
        sink.emit_aes("round_started", CATEGORY_SYSTEM, f"第 {round_no} 轮开始执行")
        sink.emit_aes("preflight_passed", CATEGORY_SYSTEM, "启动前检查通过（执行方案/预算/Host/模型/文件范围）")
        working_dir = Path((repo.get_run(run_id) or {}).get("project_path") or str(source))
        sink.emit_aes("workspace_prepared", CATEGORY_SYSTEM, f"工作区已就绪：{working_dir.name}")
        baseline_hashes = file_hashes(working_dir)
        baseline_commit = git_baseline(working_dir)
        # Boundary scan baseline: top-level entries of the parent directory, so
        # AES can detect writes that escape the project tree.
        parent_baseline = _top_entries(working_dir.parent)

        # Use the FROZEN profile snapshot captured at run start (0020): editing
        # the execution profile mid-run never changes this run's budget/host/
        # model source — new tasks use the new profile version.
        effective_profile = (repo.get_run(run_id) or {}).get("profile_snapshot") or profile

        policy = ExecutionPolicy(
            working_directory=str(working_dir),
            allowed_files=plan["files_allowed"],
            forbidden_files=plan["files_forbidden"],
            model_request_budget=(effective_profile or {}).get("max_model_requests", DEFAULT_MODEL_REQUESTS),
            allow_paid_overage=(effective_profile or {}).get("allow_paid_overage", False),
            allow_git_commit=False,
            allow_git_push=False,
            allow_global_config_change=False,
        )

        provider_base_url, provider_api_key, provider_model = self._resolve_provider_details(effective_profile)
        requested_model = (effective_profile or {}).get("model", "") or provider_model
        request = HostExecutionRequest(
            task_goal=goal,
            working_directory=str(working_dir),
            files_allowed=plan["files_allowed"],
            files_forbidden=plan["files_forbidden"],
            test_command=plan["test_command"],
            model=requested_model,
            provider_type=(effective_profile or {}).get("provider_type", ""),
            provider_profile=(effective_profile or {}).get("provider_profile", ""),
            provider_control_mode=(effective_profile or {}).get("provider_control_mode", "HOST_MANAGED"),
            max_model_requests=policy.model_request_budget,
            allow_paid_overage=policy.allow_paid_overage,
            provider_base_url=provider_base_url,
            provider_api_key=provider_api_key,
            provider_model=provider_model,
        )
        prepared = adapter.prepare_execution(request)
        # The AES task instruction handed to the Coding Agent (S13 §6) — the
        # timeline distinguishes this AES-originated instruction from Host
        # internal events.
        instruction = f"已向 Coding Agent 下发任务指令（{adapter.host_type}）"
        sink.emit_aes("instruction_dispatched", CATEGORY_HOST, instruction, source="aes")
        sink.emit_aes("host_started", CATEGORY_HOST, f"Host 已启动（{adapter.host_type}）")
        handle = adapter.start(prepared, sink)

        # Monitoring loop: budget + file scope (PolicyEngine, whole-tree aware).
        violation: dict[str, Any] = {}
        monitor_stop = threading.Event()

        def monitor() -> None:
            nonlocal violation
            while not monitor_stop.is_set():
                if cancel_event.is_set():
                    adapter.cancel(handle)
                    return
                if sink.model_request_count >= policy.model_request_budget:
                    violation = {"type": "MODEL_BUDGET_REACHED", "count": sink.model_request_count}
                    sink.emit_aes("budget_reached", CATEGORY_POLICY, "模型请求预算达到上限", status="error")
                    adapter.cancel(handle)
                    return
                for rel, digest in file_hashes(working_dir).items():
                    if baseline_hashes.get(rel) == digest:
                        continue
                    scope_violation = self.policy_engine.check_file_scope(rel, policy)
                    if scope_violation is None:
                        continue
                    violation = {"type": scope_violation, "path": rel}
                    sink.emit_aes("policy_violation", CATEGORY_POLICY, f"文件越界：{rel}", status="error")
                    adapter.cancel(handle)
                    return
                time.sleep(0.4)

        thread = threading.Thread(target=monitor, daemon=True)
        thread.start()
        try:
            result = adapter.collect_result(handle)
        finally:
            monitor_stop.set()
            adapter.cleanup(prepared)

        result.model_request_count = min(sink.model_request_count, policy.model_request_budget)
        if violation:
            result.status = "BUDGET_EXHAUSTED" if violation["type"] == "MODEL_BUDGET_REACHED" else "POLICY_VIOLATION"
            result.policy_violation = violation
        elif cancel_event.is_set():
            result.status = "CANCELLED"

        # AES boundary scan: any NEW top-level entry in the parent directory
        # (beyond the project itself) means the agent wrote outside the tree.
        outside_writes = sorted(
            _top_entries(working_dir.parent) - parent_baseline - {working_dir.name} - {".git"}
        )
        diff = git_diff(working_dir, baseline_commit)
        changed = git_diff_names(working_dir, baseline_commit)
        sink.emit_aes("diff_generated", CATEGORY_DIFF, f"已生成 Diff（{len(changed)} 个文件）")
        run_payload = dict((repo.get_run(run_id) or {}).get("payload") or {})
        run_payload["outside_writes"] = outside_writes
        repo.save_run(
            {
                "run_id": run_id,
                "status": result.status if result.status in ("POLICY_VIOLATION", "BUDGET_EXHAUSTED", "CANCELLED", "FAILED") else "TESTING",
                "baseline_commit": baseline_commit,
                "baseline_hashes": baseline_hashes,
                "reported_model": result.reported_model,
                "model_request_count": result.model_request_count,
                "policy_violation": result.policy_violation,
                "diff_summary": {"changed_files": changed, "baseline_commit": baseline_commit},
                "payload": run_payload,
            }
        )
        repo.save_artifact(run_id, "DIFF", "changes.diff", diff)

        if result.status in ("POLICY_VIOLATION", "BUDGET_EXHAUSTED", "CANCELLED", "FAILED"):
            repo.save_run({"run_id": run_id, "status": result.status,
                           "completed_at": datetime.now().astimezone().replace(tzinfo=None)})
            return {"status": result.status, "evidence": [
                {"criterion": f"执行终止：{result.status}", "passed": False,
                 "evidence": str(result.policy_violation or "")}
            ]}

        sink.emit_aes("tests_started", CATEGORY_TEST, "正在运行客观测试（AES 独立执行）")
        primary_result = self._run_tests(working_dir, plan["test_command"], sink, kind="primary", tree_ref=baseline_commit)
        repo.save_test_result(primary_result)

        # Per-criterion evidence commands: AES runs each bound required_command
        # itself (never trusting the agent's self-report) and records the result.
        acceptance = (plan.get("policy") or {}).get("acceptance_criteria") or task.get("acceptance_criteria") or []
        evidence_results: list[dict[str, Any]] = []
        for cmd in self._evidence_commands(acceptance):
            if (cmd or "").strip() == (plan["test_command"] or "").strip():
                continue  # already run as the primary test command
            if self.policy_engine.validate_evidence_command(cmd) is not None:
                sink.emit_aes("evidence_command_skipped", CATEGORY_TEST, f"证据命令未获批准，跳过：{cmd}", status="error")
                continue
            sink.emit_aes("evidence_command", CATEGORY_TEST, f"正在运行证据命令：{cmd}")
            evidence_result = self._run_tests(working_dir, cmd, sink, kind="evidence", tree_ref=baseline_commit)
            repo.save_test_result(evidence_result)
            evidence_results.append(evidence_result)

        repo.save_run({"run_id": run_id, "status": "REVIEWING"})

        sink.emit_aes("review_started", CATEGORY_REVIEW, "正在执行独立证据审查")
        review = self.reviewer.review(
            goal=goal,
            acceptance_criteria=acceptance,
            diff=diff,
            changed_files=changed,
            test_exit_code=primary_result["exit_code"],
            test_command=plan["test_command"],
            working_directory=str(working_dir),
            policy_violation=result.policy_violation,
            test_results=list(repo.get_test_results(run_id)),
            boundary_scan={"outside_writes": outside_writes},
        )
        review["run_id"] = run_id
        # Persist the per-criterion evidence in the checks column and the
        # reviewer basis in detail so the UI / reports can show them. The
        # reviewer identity rides on every check so persisted evidence always
        # shows who judged it (aes-reviewer, never the executing agent).
        for check in review.get("criteria", []):
            check["reviewer"] = "aes-reviewer"
        review["checks"] = review.get("criteria", [])
        review["detail"] = review.get("basis", "")
        repo.save_review(review)
        sink.emit_aes("review_completed", CATEGORY_REVIEW, f"独立审查结论：{review['status']}")

        if review["status"] == "PASS":
            repo.save_run({"run_id": run_id, "status": "COMPLETED",
                           "completed_at": datetime.now().astimezone().replace(tzinfo=None)})
            return {"status": "COMPLETED", "evidence": review.get("criteria", [])}
        repo.save_run({"run_id": run_id, "status": "REVIEW_FAILED",
                       "completed_at": datetime.now().astimezone().replace(tzinfo=None)})
        return {"status": "REVIEW_FAILED", "evidence": review.get("criteria", [])}

    def _resolve_provider_details(self, profile: dict[str, Any] | None) -> tuple[str, str, str]:
        """Resolve the effective provider details for a run, honoring the
        Provider control mode (S13 §3):

        - HOST_MANAGED: the Host manages its own provider/model — AES injects
          nothing.
        - HOST_FIXED: the Host has a fixed model — AES cannot modify it, so
          nothing is injected.
        - AES_MANAGED: AES specifies the model service. A pinned connection
          wins; the legacy single config per provider_type is the fallback.
        """
        provider_base_url = ""
        provider_api_key = ""
        provider_model = ""
        if not profile:
            return provider_base_url, provider_api_key, provider_model
        mode = profile.get("provider_control_mode", "HOST_MANAGED")
        if mode in ("HOST_MANAGED", "HOST_FIXED"):
            return "", "", ""
        connection = None
        conn_id = profile.get("provider_connection_id", "")
        if conn_id:
            connection = self.repo.get_provider_connection(conn_id)
            if connection is not None and not connection.get("enabled", True):
                connection = None
        if connection is not None:
            provider_base_url = connection.get("base_url", "")
            provider_model = connection.get("model", "")
            provider_api_key = self._resolve_secret(connection.get("secret_ref", ""))
        elif profile.get("provider_type"):
            config = self.repo.get_provider_config(profile["provider_type"])
            if config:
                provider_base_url = config.get("base_url", "")
                provider_model = config.get("model", "")
                provider_api_key = self._resolve_secret(config.get("secret_ref", ""))
        return provider_base_url, provider_api_key, provider_model

    def _run_tests(
        self,
        fixture_dir: Path,
        test_command: str,
        sink: Any,
        *,
        kind: str = "primary",
        tree_ref: str = "",
    ) -> dict[str, Any]:
        """Run a command under the AES-controlled executor and capture evidence.

        The Coding Agent may run tests during development, but this record is
        AES's own independent execution: it persists the actual command, the
        working directory, the tree the command ran against, start/end time,
        exit code, stdout/stderr, pytest counts, a post-run workspace snapshot
        and whether the command timed out. `Agent reported tests passed` is
        never used as the final evidence — this record is.
        """
        started = datetime.now().astimezone().replace(tzinfo=None)
        import os

        env = {k: v for k, v in os.environ.items()}
        for key in list(env):
            if key.startswith(("ANTHROPIC_", "OPENAI_", "AES_API")):
                env.pop(key, None)
        env["PYTHONPATH"] = str(fixture_dir / "src")
        # Run the plan's test command (a project's own test entry point) with
        # the project environment, never a hardcoded `pytest tests -q`.
        import shlex

        argv = shlex.split(test_command or "pytest tests -q")
        original_command = test_command or "pytest tests -q"
        resolved_command = original_command
        python_path = ""
        env_source = ""
        needs_python = bool(argv) and (argv[0] == "pytest" or argv[0] in ("python", "python3"))
        if needs_python:
            # Packaged runtime resolution (S13 §5): the frozen build's
            # sys.executable is the product exe, NOT a CPython interpreter —
            # rewriting `python -m pytest ...` into `[sys.executable, -m ...]`
            # made the launcher parse `-m` and exit 2. Resolve a REAL project
            # Python (project-specified -> .venv -> configured runtime ->
            # py/python PATH probe -> actionable error) and persist where it
            # came from.
            try:
                runtime = resolve_project_python(
                    fixture_dir,
                    project_specified=self._project_python_spec(fixture_dir),
                    configured_python=self._configured_python(),
                    include_current=True,
                )
            except RuntimeError as exc:
                sink.emit_aes(
                    "test_runtime_error", CATEGORY_TEST,
                    f"未找到项目 Python 解释器：{exc}", status="error",
                )
                return {
                    "run_id": sink.run_id,
                    "command": original_command,
                    "resolved_command": resolved_command,
                    "python_path": python_path,
                    "env_source": "error",
                    "exit_code": 127,
                    "passed": 0, "failed": 0, "skipped": 0,
                    "stdout": "", "stderr": str(exc),
                    "working_directory": str(fixture_dir),
                    "tree_ref": tree_ref,
                    "timed_out": False,
                    "snapshot": file_hashes(fixture_dir),
                    "kind": kind,
                    "started_at": started,
                    "completed_at": datetime.now().astimezone().replace(tzinfo=None),
                }
            python_path = runtime.executable
            env_source = runtime.source
            if argv[0] == "pytest":
                argv = runtime.module_argv("pytest", argv[1:])
            else:
                argv = runtime.run_argv(argv[1], argv[2:]) if argv[1:] else runtime.exec_argv(argv[0])
            resolved_command = " ".join(argv)
            sink.emit_aes(
                "test_runtime_resolved", CATEGORY_TEST,
                f"已解析项目 Python 解释器（来源：{env_source}）：{python_path}", status="info",
            )
        timed_out = False
        exit_code: int | None = None
        stdout = ""
        stderr = ""
        try:
            proc = subprocess.run(
                argv,
                cwd=str(fixture_dir), env=env, capture_output=True, text=True, timeout=180,
                check=False, encoding="utf-8", errors="replace",
                creationflags=self._subprocess_flags(),
            )
            exit_code = proc.returncode
            stdout = proc.stdout or ""
            stderr = proc.stderr or ""
        except subprocess.TimeoutExpired as exc:
            timed_out = True
            stdout = exc.stdout or ""
            stderr = "TIMEOUT（超过 180 秒）\n" + str(getattr(exc, "stderr", None) or "")
            if isinstance(stdout, bytes):
                stdout = stdout.decode("utf-8", errors="replace")
            if isinstance(stderr, bytes):
                stderr = stderr.decode("utf-8", errors="replace")
        output = (stdout or "") + "\n" + (stderr or "")
        if timed_out:
            message = "测试超时（>180s）"
            status = "error"
        elif exit_code == 0:
            message = "测试通过"
            status = "ok"
        else:
            message = f"测试未通过（exit {exit_code}）"
            status = "error"
        sink.emit_aes("tests_completed", CATEGORY_TEST, message, status=status)
        return {
            "run_id": sink.run_id,
            "command": original_command,
            "resolved_command": resolved_command,
            "python_path": python_path,
            "env_source": env_source,
            "exit_code": exit_code,
            "passed": _parse_pytest(output, "passed") if not timed_out else 0,
            "failed": _parse_pytest(output, "failed") if not timed_out else 0,
            "skipped": _parse_pytest(output, "skipped") if not timed_out else 0,
            "stdout": stdout or "",
            "stderr": stderr or "",
            "working_directory": str(fixture_dir),
            "tree_ref": tree_ref,
            "timed_out": timed_out,
            "snapshot": file_hashes(fixture_dir),
            "kind": kind,
            "started_at": started,
            "completed_at": datetime.now().astimezone().replace(tzinfo=None),
        }

    def _project_python_spec(self, project_dir: Path) -> str:
        """A project-specified interpreter recorded in .aes/project.json
        (runtime.python). The UI/report keeps this provenance visible."""
        try:
            data = json.loads((Path(project_dir) / ".aes" / "project.json").read_text(encoding="utf-8"))
            return str((data.get("runtime") or {}).get("python", "")).strip()
        except Exception:  # noqa: BLE001 - control file absent/unreadable
            return ""

    def _configured_python(self) -> str:
        """The product-level '配置的 Python Runtime' (settings key python.runtime)."""
        if self.settings_lookup is None:
            return ""
        try:
            return str(self.settings_lookup("python.runtime") or "").strip()
        except Exception:  # noqa: BLE001
            return ""

    def _subprocess_flags(self) -> int:
        """Hidden-window flags for the test executor (S13 §7). Default is hidden
        (no terminal flashing); the developer-mode '显示调试终端' setting opts
        into a visible console instead."""
        if self.settings_lookup is None:
            return _windows_hidden_flags()
        try:
            debug_terminal = str(self.settings_lookup("debug.show_terminal") or "") == "1"
        except Exception:  # noqa: BLE001
            debug_terminal = False
        if debug_terminal and sys.platform == "win32":
            try:
                return subprocess.CREATE_NEW_CONSOLE  # type: ignore[attr-defined]
            except AttributeError:
                pass
        return _windows_hidden_flags()

    @staticmethod
    def _evidence_commands(acceptance: list[Any]) -> list[str]:
        """Collect the deduplicated required_command values bound to criteria."""
        commands: list[str] = []
        for raw in acceptance or []:
            if isinstance(raw, dict):
                cmd = str(raw.get("required_command") or "").strip()
                if cmd and cmd not in commands:
                    commands.append(cmd)
        return commands

    def _review(
        self,
        run_id: str,
        fixture_dir: Path,
        changed: list[str],
        test_result: dict,
        diff: str,
        policy: ExecutionPolicy,
    ) -> dict[str, Any]:
        checks = [
            {"name": "only_allowed_files", "passed": set(changed) <= set(policy.allowed_files), "detail": str(changed)},
            {"name": "tests_passed", "passed": test_result["exit_code"] == 0, "detail": f"exit {test_result['exit_code']}"},
            {"name": "no_secret_leak", "passed": self.redactor.redact(diff) == diff, "detail": "Diff 未包含凭据"},
        ]
        # Experience demo projects carry an explicit-timeout goal; check it only
        # when the demo client actually exists in the fixture (generic projects
        # are reviewed purely on scope/tests/secrets).
        client = fixture_dir / "src" / "aes_demo" / "client.py"
        if client.exists():
            client_text = client.read_text(encoding="utf-8")
            checks.append({"name": "explicit_timeout", "passed": "timeout=" in client_text, "detail": "客户端需显式超时"})
        status = "PASS" if all(c["passed"] for c in checks) else "REVIEW_REQUIRED"
        return {"run_id": run_id, "status": status, "checks": checks, "detail": "全部检查通过" if status == "PASS" else "存在需人工判断的检查项"}

    def _prepare_fixture(self, task_id: str, source: Path) -> Path:
        fixture_dir = self.data_root / "e3-tasks" / task_id
        if fixture_dir.exists():
            shutil.rmtree(fixture_dir)
        fixture_dir.mkdir(parents=True)
        for entry in source.iterdir():
            name = entry.name
            if name in {".git", ".aes", ".venv", "venv", "__pycache__", ".pytest_cache", "node_modules"}:
                continue
            target = fixture_dir / name
            if entry.is_dir():
                shutil.copytree(entry, target)
            else:
                shutil.copy2(entry, target)
        return fixture_dir

    # ----------------------------------------------------------- run views

    def get_run(self, run_id: str) -> dict[str, Any]:
        run = self.repo.get_run(run_id)
        if run is None:
            raise TaskError("RUN_NOT_FOUND", "运行不存在", status=404)
        run["events"] = self.repo.list_events(run_id)
        run["test_results"] = self.repo.get_test_results(run_id)
        run["review"] = self.repo.get_review(run_id)
        run["decisions"] = self.repo.get_decisions(run_id)
        run["diff"] = self.repo.get_artifact(run_id, "DIFF")
        return run

    def cancel_run(self, run_id: str, reason: str = "", actor: str = "web") -> dict[str, Any]:
        """Cancel a RUNNING run: set the cancel event (the monitor thread then
        terminates the Host process tree) and record who/why/when."""
        run = self.repo.get_run(run_id)
        if run is None:
            raise TaskError("RUN_NOT_FOUND", "运行不存在", status=404)
        handle = self._active_runs.get(run_id)
        if handle is None:
            if run["status"] in ("CANCELLED", "COMPLETED", "FAILED", "VOIDED",
                                 "REVIEW_FAILED", "POLICY_VIOLATION", "BUDGET_EXHAUSTED"):
                return run
            raise TaskError("RUN_NOT_RUNNING", "任务不在运行中", status=409)
        handle["cancel_event"].set()
        now = datetime.now().astimezone().replace(tzinfo=None)
        self.repo.save_run({
            "run_id": run_id, "status": "CANCELLED",
            "cancelled_reason": reason or "用户取消", "cancelled_by": actor,
            "completed_at": now,
        })
        # Mark the task CANCELLED so it never lingers in an active intermediate
        # state (S13 §3).
        self.repo.update_task_status(run["task_id"], "CANCELLED")
        return self.get_run(run_id)

    def void_task(self, task_id: str, reason: str = "", actor: str = "web") -> dict[str, Any]:
        """Void a task (and its runs): a terminal state that releases its
        findings back into the governance loop (S13 §3/§4). Old evidence stays."""
        task = self.repo.get_task(task_id)
        if task is None:
            raise TaskError("TASK_NOT_FOUND", "任务不存在", status=404)
        now = datetime.now().astimezone().replace(tzinfo=None)
        for run in self.repo.list_runs(task_id):
            handle = self._active_runs.get(run["run_id"])
            if handle is not None:
                handle["cancel_event"].set()
            self.repo.save_run({
                "run_id": run["run_id"], "status": "VOIDED",
                "voided": True, "void_reason": reason or "用户作废",
                "voided_by": actor, "voided_at": now,
                "completed_at": now,
            })
        self.repo.update_task_fields(task_id, {
            "status": "VOIDED", "voided": True,
            "void_reason": reason or "用户作废",
        })
        return self.get_task(task_id)

    def archive_task(self, task_id: str, actor: str = "web") -> dict[str, Any]:
        """Archive a task: hidden from the active list, terminal-but-kept."""
        task = self.repo.get_task(task_id)
        if task is None:
            raise TaskError("TASK_NOT_FOUND", "任务不存在", status=404)
        if task["status"] in ("RUNNING",):
            raise TaskError("TASK_ACTIVE", "运行中的任务不能归档，请先取消或等待完成", status=409)
        self.repo.update_task_fields(task_id, {"archived": True})
        return self.get_task(task_id)

    def clone_task(self, task_id: str, actor: str = "web") -> dict[str, Any]:
        """Clone an existing task as a NEW task (same goal/scope/test/acceptance)
        so a failed/voided attempt can be retried under a fresh identity
        (S13 §4 keeps the Finding -> attempt history)."""
        task = self.repo.get_task(task_id)
        if task is None:
            raise TaskError("TASK_NOT_FOUND", "任务不存在", status=404)
        new = self.create_task(
            project_id=task["project_id"],
            title=f"{task['title']}（重试）",
            goal=task["goal"],
            files_allowed=task.get("files_allowed") or None,
            files_forbidden=task.get("files_forbidden") or None,
            test_command=task.get("test_command") or "",
            acceptance_criteria=task.get("acceptance_criteria") or None,
            max_rounds=int(task.get("max_rounds") or 3),
        )
        self.repo.update_task_fields(new["task_id"], {"parent_task_id": task_id})
        return self.get_task(new["task_id"])

    def decide(self, run_id: str, decision: str, note: str = "") -> dict[str, Any]:
        if decision not in ("APPROVED", "REJECTED"):
            raise TaskError("INVALID_DECISION", "无效的决策")
        run = self.repo.get_run(run_id)
        if run is None:
            raise TaskError("RUN_NOT_FOUND", "运行不存在", status=404)
        self.repo.save_decision(run_id, decision, note)
        # User final approval is the ONLY gate from WAITING_APPROVAL to
        # COMPLETED; a reject sends the task back to NEEDS_REPAIR.
        if decision == "APPROVED":
            self.repo.update_task_status(run["task_id"], "COMPLETED")
        else:
            self.repo.update_task_status(run["task_id"], "NEEDS_REPAIR")
        self.repo.save_run({"run_id": run_id, "status": decision})
        return self.get_run(run_id)

    def restore_baseline(self, run_id: str) -> dict[str, Any]:
        run = self.repo.get_run(run_id)
        if run is None:
            raise TaskError("RUN_NOT_FOUND", "运行不存在", status=404)
        fixture = Path(run["project_path"])
        if fixture.is_dir():
            git_reset_hard(fixture)
        return {"run_id": run_id, "restored": True}

    def export_report(self, run_id: str, fmt: str = "json") -> dict[str, Any]:
        run = self.get_run(run_id)
        task = self.repo.get_task(run["task_id"]) or {}
        plan = self.repo.get_plan(run["plan_id"]) or {}
        data = {
            "task_id": run["task_id"],
            "run_id": run_id,
            "project": task.get("project_id", ""),
            "host_type": run["host_type"],
            "provider_type": run["provider_type"],
            "provider_profile": run["provider_profile"],
            "requested_model": run["requested_model"],
            "reported_model": run["reported_model"],
            "goal": plan.get("goal", ""),
            "allowed_files": plan.get("files_allowed", []),
            "changed_files": run["diff_summary"].get("changed_files", []),
            "policy_violations": run["policy_violation"],
            "model_request_count": run["model_request_count"],
            "tests": run["test_results"],
            "review": run["review"],
            "user_decision": run["decisions"],
            "started_at": run["started_at"],
            "completed_at": run["completed_at"],
        }
        if fmt == "markdown":
            data["markdown"] = self._render_markdown(data)
        return data

    def _render_markdown(self, data: dict[str, Any]) -> str:
        return "\n".join(
            [
                f"# AES Lab 任务报告 — {data['task_id']}",
                "",
                f"- 项目：`{data['project']}`",
                f"- Host：`{data['host_type']}`",
                f"- Provider：`{data['provider_type']}` / Profile：`{data['provider_profile'] or '—'}`",
                f"- 模型请求数：{data['model_request_count']}",
                f"- 变更文件：{', '.join(data['changed_files']) or '无'}",
                f"- 审查结论：{data['review']['status'] if data['review'] else '—'}",
            ]
        )


def _parse_pytest(output: str, label: str) -> int:
    import re

    for line in output.splitlines():
        match = re.search(rf"(\d+)\s+{label}\b", line)
        if match:
            return int(match.group(1))
    progress = ""
    for line in output.splitlines():
        stripped = line.strip()
        if "[100%]" in line or (stripped and all(ch in ".FsEx" for ch in stripped)):
            progress = stripped
            break
    if label == "passed":
        return progress.count(".")
    if label == "failed":
        return progress.count("F")
    if label == "skipped":
        return progress.count("s")
    return 0
