"""S13 Usability Repair: productized configuration center (S13 §2).

Aggregates every user-visible configuration item with Chinese metadata:
中文名称 / 说明 / 用途 / 是否必填 / 默认值 / 示例 / 风险提示 / 生效时机.
Items are grouped for the settings page:

    Agent Host / Model Provider / Execution Profile / 安全与权限 / 任务预算 / 日志与诊断

Secrets are never rendered in full: only their reference is exposed, plus a
masked preview.
"""

from __future__ import annotations

import json
from typing import Any

from aes_api.version import PRODUCT_VERSION


def _mask_secret(ref: str) -> str:
    if not ref:
        return ""
    if ref.startswith("env:"):
        return f"环境变量 {ref[4:]}"
    if ref.startswith("session:"):
        return "本会话密钥（已保存，界面不显示明文）"
    return "已配置（不显示明文）"


class ConfigCenterService:
    def __init__(self, product: Any) -> None:
        self.product = product

    def catalog(self) -> dict[str, Any]:
        e3 = self.product.e3
        dirs = self.product.dirs
        host_groups, provider_groups, profile_groups, budget_groups = self._execution_groups()
        settings = self._product_settings()

        groups: list[dict[str, Any]] = [
            {
                "key": "agent_host",
                "zh_name": "Coding Agent 执行器",
                "description": "谁在执行任务：Coding Agent 执行器（Agent Host）是接收任务并修改代码的执行器。",
                "items": self._agent_host_items(),
            },
            {
                "key": "model_provider",
                "zh_name": "模型服务",
                "description": "模型从哪里调用：模型服务（Model Provider）为 AES 或支持注入的 Host 提供模型能力。"
                "每个「连接」是一个独立的模型服务实例，可同时配置多个、并存使用。",
                "items": provider_groups,
            },
            {
                "key": "execution_profile",
                "zh_name": "执行方案",
                "description": "把「哪个执行器 + 哪个模型服务 + 什么预算」组合成一份可复用的执行配置（Execution Profile）。",
                "items": profile_groups,
            },
            {
                "key": "security_permissions",
                "zh_name": "安全与权限",
                "description": "控制 Agent 能做什么：文件范围、Git 提交/推送权限、密钥处理。",
                "items": self._security_items(settings),
            },
            {
                "key": "task_budget",
                "zh_name": "任务预算",
                "description": "控制任务的成本与风险：模型请求上限、是否允许超额付费。",
                "items": budget_groups,
            },
            {
                "key": "logs_diagnostics",
                "zh_name": "日志与诊断",
                "description": "诊断、日志与版本信息，用于排查问题。",
                "items": self._diagnostics_items(dirs),
            },
        ]
        return {
            "groups": groups,
            "product_version": PRODUCT_VERSION,
            "presets": self._recommended_presets(),
            "secret_policy": "完整 Secret 只在配置时写入；界面始终不显示明文。",
        }

    # ------------------------------------------------------------- helpers

    def _product_settings(self) -> dict[str, str]:
        return {
            s.get("key"): s.get("value") or ""
            for s in self.product.product_repository.list_product_settings()
        }

    def _agent_host_items(self) -> list[dict[str, Any]]:
        e3 = self.product.e3
        items: list[dict[str, Any]] = []
        for host in e3.list_agent_hosts():
            host_type = host["host_type"]
            status = e3.host_status(host_type)
            config = status if status.get("configured") else {}
            caps = host.get("capabilities") or {}
            items.append(
                {
                    "key": f"host.{host_type}",
                    "group": "agent_host",
                    "zh_name": self._host_zh(host_type),
                    "english_field": host_type,
                    "description": self._host_desc(host_type),
                    "purpose": "选择负责执行任务的 Agent Host 及其能力。",
                    "required": False,
                    "default": "fixture（离线测试）",
                    "example": self._host_example(host_type),
                    "risk": "仅选择你信任的、本机已安装的执行器。",
                    "applies_when": "创建 Execution Profile 并启动任务时",
                    "type": "select",
                    "value": host_type,
                    "value_label": f"{host_type} · {status.get('status', '未检测')}",
                    "options": [{"value": host_type, "label": host_type}],
                    "page_href": "/hosts",
                    "capabilities": caps,
                }
            )
        return items

    def _execution_groups(self) -> tuple[list, list, list, list]:
        """Build provider / profile / budget items in one pass over the e3 repo."""
        e3 = self.product.e3
        provider_items: list[dict[str, Any]] = []

        # Model-usage roles (S13 §3): AES 规划模型 / AES 审查模型 / Coding Agent 模型.
        roles = [
            {
                "key": "role.planning",
                "zh_name": "AES 规划模型",
                "description": "生成需求、架构方案与里程碑。",
                "purpose": "自然语言创建项目时由 AES 调用。",
            },
            {
                "key": "role.review",
                "zh_name": "AES 审查模型",
                "description": "辅助独立 Review。当前 AES 独立审查基于 Diff + 测试证据，不调用模型。",
                "purpose": "为后续引入模型辅助审查预留的角色位。",
            },
            {
                "key": "role.coding",
                "zh_name": "Coding Agent 模型",
                "description": "由 Coding Agent 执行器使用；若执行方案选择「Host 自行管理」，模型由执行器管理。",
                "purpose": "执行方案中模型来源为 Coding Agent 时生效。",
            },
        ]
        for role in roles:
            provider_items.append(
                {
                    **role,
                    "group": "model_provider",
                    "required": False,
                    "default": "—",
                    "example": "—",
                    "risk": "—",
                    "applies_when": "对应角色被使用时",
                    "type": "info",
                    "value": "",
                    "options": [],
                    "page_href": "/providers",
                }
            )

        # Model-service connections (multi-instance; the primary management
        # surface). Each connection is one provider instance with its own
        # address / model / secret reference / purpose / default marker.
        for connection in e3.list_model_connections():
            purpose_zh = {
                "planning": "AES 规划",
                "review": "AES 审查",
                "coding": "Coding Agent",
                "any": "通用",
            }.get(connection.get("purpose", "any"), connection.get("purpose", "any"))
            provider_items.append(
                {
                    "key": f"connection.{connection['connection_id']}",
                    "group": "model_provider",
                    "zh_name": connection.get("name", connection["connection_id"]),
                    "english_field": connection["connection_id"],
                    "description": (
                        f"模型服务连接（{self._provider_zh(connection['provider_type'])}）· "
                        f"用途：{purpose_zh} · {'默认' if connection.get('is_default') else '非默认'} · "
                        f"{'已启用' if connection.get('enabled') else '已禁用'}"
                    ),
                    "purpose": "为 AES 或支持注入的 Host 提供模型能力。",
                    "required": True,
                    "default": "未配置",
                    "example": "https://api.example.com/v1 · gpt-4o",
                    "risk": "模型调用可能产生费用；请只填入你信任的服务商地址。密钥不显示明文。",
                    "applies_when": "被执行方案引用或作为规划/审查模型时立即生效",
                    "type": "object",
                    "value": {
                        "connection_id": connection["connection_id"],
                        "provider_type": connection["provider_type"],
                        "profile_id": connection.get("profile_id", ""),
                        "base_url": connection.get("base_url", ""),
                        "model": connection.get("model", ""),
                        "secret_ref": _mask_secret(connection.get("secret_ref", "")),
                        "status": connection.get("status", "UNCONFIGURED"),
                        "enabled": connection.get("enabled", True),
                        "is_default": connection.get("is_default", False),
                        "purpose": connection.get("purpose", "any"),
                    },
                    "page_href": "/providers",
                    "configured": connection.get("status") == "CONFIGURED",
                }
            )

        # Provider adapter registry (type-level, informational).
        for provider in e3.list_providers():
            ptype = provider["provider_type"]
            caps = provider.get("capabilities") or {}
            provider_items.append(
                {
                    "key": f"provider.{ptype}",
                    "group": "model_provider",
                    "zh_name": self._provider_zh(ptype),
                    "english_field": ptype,
                    "description": self._provider_desc(ptype),
                    "purpose": "模型服务的接口类型。",
                    "required": not caps.get("local_model", False),
                    "default": "注册即可用",
                    "example": "—",
                    "risk": "—",
                    "applies_when": "创建模型服务连接时选择接口类型",
                    "type": "info",
                    "value": ptype,
                    "options": [],
                    "page_href": "/providers",
                }
            )
        for profile in e3.list_profiles():
            provider_items.append(
                {
                    "key": f"profile.{profile['profile_id']}",
                    "group": "model_provider",
                    "zh_name": profile.get("display_name", profile["profile_id"]),
                    "english_field": profile["profile_id"],
                    "description": "供应商预设（如 Xiaomi MiMo / 自定义 OpenAI 兼容），只是预填参数的兼容预设，不是独立模型服务。",
                    "purpose": "创建模型服务连接时选择供应商预设。",
                    "required": False,
                    "default": "—",
                    "example": profile.get("default_base_url", ""),
                    "risk": "—",
                    "applies_when": "配置模型服务连接时",
                    "type": "info",
                    "value": profile["profile_id"],
                    "value_label": f"{profile.get('adapter_type', '')} · {profile.get('display_name', '')}",
                    "options": [],
                    "page_href": "/providers",
                }
            )

        profile_items: list[dict[str, Any]] = []
        budget_items: list[dict[str, Any]] = []
        for xp in e3.list_execution_profiles():
            mode_label = {
                "AES_MANAGED": "AES 指定模型服务",
                "HOST_MANAGED": "Host 自行管理模型",
                "HOST_FIXED": "Host 固定模型（AES 无法修改）",
                "UNSUPPORTED": "不受支持",
            }.get(xp.get("provider_control_mode", ""), xp.get("provider_control_mode", ""))
            profile_items.append(
                {
                    "key": f"execution.{xp['profile_id']}",
                    "group": "execution_profile",
                    "zh_name": xp["name"],
                    "english_field": xp["profile_id"],
                    "description": (
                        f"执行器 {xp['host_type']} + 模型来源 {mode_label}"
                        f"{' + ' + str(xp.get('provider_connection_id', '')) if xp.get('provider_connection_id') else ''}"
                    ),
                    "purpose": "任务运行时使用的执行器 / 模型来源组合。",
                    "required": False,
                    "default": "—",
                    "example": "如：通用命令执行器 + OpenAI 兼容模型服务",
                    "risk": "选择付费模型服务会产生模型调用费用。",
                    "applies_when": "启动任务选择此执行方案时立即生效",
                    "type": "object",
                    "value": {
                        "host_type": xp["host_type"],
                        "provider_type": xp.get("provider_type", ""),
                        "provider_profile": xp.get("provider_profile", ""),
                        "provider_connection_id": xp.get("provider_connection_id", ""),
                        "model": xp.get("model", ""),
                        "mode": xp.get("provider_control_mode", "HOST_MANAGED"),
                        "mode_label": mode_label,
                        "max_model_requests": xp.get("max_model_requests", 20),
                        "allow_paid_overage": xp.get("allow_paid_overage", False),
                    },
                    "page_href": "/execution-profiles",
                }
            )
            budget_items.append(
                {
                    "key": f"budget.max_model_requests.{xp['profile_id']}",
                    "group": "task_budget",
                    "zh_name": f"模型请求上限（{xp['name']}）",
                    "english_field": "max_model_requests",
                    "description": "一次任务最多允许发起的模型请求次数。",
                    "purpose": "防止任务失控导致成本/时间膨胀。",
                    "required": True,
                    "default": "20",
                    "example": "20",
                    "risk": "超出上限后任务会被终止；设置过小可能让复杂任务无法完成。",
                    "applies_when": "下一次启动任务时生效",
                    "type": "number",
                    "value": xp.get("max_model_requests", 20),
                    "options": [],
                    "page_href": "/execution-profiles",
                }
            )
            budget_items.append(
                {
                    "key": f"budget.allow_paid_overage.{xp['profile_id']}",
                    "group": "task_budget",
                    "zh_name": f"允许超额付费（{xp['name']}）",
                    "english_field": "allow_paid_overage",
                    "description": "达到请求上限后是否允许继续产生费用。",
                    "purpose": "严格控制预算时保持关闭。",
                    "required": False,
                    "default": "否",
                    "example": "否",
                    "risk": "开启后可能产生额外的模型费用。",
                    "applies_when": "下一次启动任务时生效",
                    "type": "boolean",
                    "value": xp.get("allow_paid_overage", False),
                    "options": [],
                    "page_href": "/execution-profiles",
                }
            )
        return [], provider_items, profile_items, budget_items

    def _security_items(self, settings: dict[str, str]) -> list[dict[str, Any]]:
        allow_commit = settings.get("policy.allow_git_commit", "0") == "1"
        allow_push = settings.get("policy.allow_git_push", "0") == "1"
        return [
            {
                "key": "security.allow_git_commit",
                "group": "security_permissions",
                "zh_name": "允许 Agent 创建 Git 提交",
                "english_field": "allow_git_commit",
                "description": "是否允许 Agent 在任务中执行 git commit。",
                "purpose": "默认关闭，防止任务自动改写提交历史。",
                "required": False,
                "default": "否",
                "example": "否",
                "risk": "开启后 Agent 可能创建提交记录。",
                "applies_when": "策略校验时立即生效",
                "type": "boolean",
                "value": allow_commit,
                "options": [],
                "page_href": "/tasks",
            },
            {
                "key": "security.allow_git_push",
                "group": "security_permissions",
                "zh_name": "允许 Agent 推送到远程仓库",
                "english_field": "allow_git_push",
                "description": "是否允许 Agent 执行 git push。",
                "purpose": "默认关闭，防止任务把代码推送到远端。",
                "required": False,
                "default": "否",
                "example": "否",
                "risk": "开启后 Agent 可能把本地提交推送到远程，影响共享仓库。",
                "applies_when": "策略校验时立即生效",
                "type": "boolean",
                "value": allow_push,
                "options": [],
                "page_href": "/tasks",
            },
            {
                "key": "security.secret_handling",
                "group": "security_permissions",
                "zh_name": "密钥处理",
                "english_field": "secret_ref",
                "description": "Provider 密钥只以引用形式保存，界面不显示明文。",
                "purpose": "防止密钥泄露到日志或界面。",
                "required": False,
                "default": "引用保存",
                "example": "env:ANTHROPIC_AUTH_TOKEN",
                "risk": "请勿把真实密钥粘贴到源码或配置文件中。",
                "applies_when": "始终生效",
                "type": "info",
                "value": _mask_secret(settings.get("provider.secret_ref", "")),
                "options": [],
                "page_href": "/providers",
            },
        ]

    def _diagnostics_items(self, dirs: Any) -> list[dict[str, Any]]:
        health = self.product.health.check()
        return [
            {
                "key": "logs.version",
                "group": "logs_diagnostics",
                "zh_name": "产品版本",
                "english_field": "product_version",
                "description": "当前 AES Lab 版本。",
                "purpose": "排查版本相关问题时使用。",
                "required": False,
                "default": PRODUCT_VERSION,
                "example": PRODUCT_VERSION,
                "risk": "—",
                "applies_when": "—",
                "type": "info",
                "value": PRODUCT_VERSION,
                "options": [],
                "page_href": "/settings",
            },
            {
                "key": "logs.service_status",
                "group": "logs_diagnostics",
                "zh_name": "服务状态",
                "english_field": "overall",
                "description": "本地后端服务是否健康。",
                "purpose": "启动异常时确认后端是否就绪。",
                "required": False,
                "default": "—",
                "example": "OK",
                "risk": "—",
                "applies_when": "—",
                "type": "info",
                "value": health["overall"],
                "options": [],
                "page_href": "/settings",
            },
            {
                "key": "logs.data_directory",
                "group": "logs_diagnostics",
                "zh_name": "数据目录",
                "english_field": "data_directory",
                "description": "项目数据、数据库与设置的存放位置。",
                "purpose": "备份或清理数据时使用。",
                "required": False,
                "default": str(dirs.data),
                "example": str(dirs.data),
                "risk": "请勿手动删除；卸载默认保留。",
                "applies_when": "始终生效",
                "type": "path",
                "value": str(dirs.data),
                "options": [],
                "page_href": "/settings",
            },
            {
                "key": "logs.log_directory",
                "group": "logs_diagnostics",
                "zh_name": "日志目录",
                "english_field": "log_directory",
                "description": "launcher.log 与 backend.log 的存放位置。",
                "purpose": "启动失败或任务异常时查看日志。",
                "required": False,
                "default": str(dirs.logs),
                "example": str(dirs.logs),
                "risk": "日志可能包含路径信息，分享前请脱敏。",
                "applies_when": "始终生效",
                "type": "path",
                "value": str(dirs.logs),
                "options": [],
                "page_href": "/settings",
            },
        ]

    def _recommended_presets(self) -> list[dict[str, Any]]:
        return [
            {
                "preset_id": "offline-sandbox",
                "zh_name": "离线安全预设",
                "description": "用 Fixture Host + 确定性 Provider，不访问网络、不产生费用。",
                "applies_to": ["execution_profile"],
            },
            {
                "preset_id": "generic-command",
                "zh_name": "通用命令预设",
                "description": "Generic Command Host + OpenAI 兼容 Provider，适合接入常见模型服务。",
                "applies_to": ["agent_host", "model_provider"],
            },
            {
                "preset_id": "strict-budget",
                "zh_name": "严格预算预设",
                "description": "模型请求上限 20、禁止超额付费、禁止 git push。",
                "applies_to": ["task_budget", "security_permissions"],
            },
        ]

    # ------------------------------------------------- brand-neutral labels

    @staticmethod
    def _host_zh(host_type: str) -> str:
        return {
            "fixture": "离线测试 Host（Fixture）",
            "command": "通用命令 Host",
            "claude-code": "Claude Code Host（兼容）",
        }.get(host_type, f"Agent Host · {host_type}")

    @staticmethod
    def _host_desc(host_type: str) -> str:
        return {
            "fixture": "内置离线执行器，用于演示与自动化测试，不调用任何真实模型。",
            "command": "通过命令行运行的通用执行器，适用于脚本化任务。",
            "claude-code": "通过 Claude Code CLI 执行任务的兼容适配器（需本机安装）。",
        }.get(host_type, "通过通用适配器接入的 Agent Host。")

    @staticmethod
    def _host_example(host_type: str) -> str:
        return {
            "fixture": "直接可用",
            "command": "本机已安装的命令行工具",
            "claude-code": "已安装 claude 命令",
        }.get(host_type, "—")

    @staticmethod
    def _provider_zh(provider_type: str) -> str:
        return {
            "deterministic": "确定性 Provider（离线）",
            "openai-compatible": "OpenAI 兼容 Provider",
        }.get(provider_type, f"Model Provider · {provider_type}")

    @staticmethod
    def _provider_desc(provider_type: str) -> str:
        return {
            "deterministic": "内置离线 Provider，不访问网络，用于演示与测试。",
            "openai-compatible": "支持 OpenAI /chat/completions 协议的服务商，"
            "可通过资料接入任意兼容端点（含 Anthropic 兼容端点）。",
        }.get(provider_type, "通过通用适配器接入的 Model Provider。")
