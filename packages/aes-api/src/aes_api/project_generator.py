"""S13 Agent Governance: natural-language project specification (S13 §6 / boundary).

A user describes a project in natural language; AES returns a reviewable
architecture proposal PLUS milestones and acceptance criteria (AES designs).
Nothing is written to disk before the user approves the architecture.

After approval AES does NOT create business code. It only:
  - creates the workspace / target directory;
  - writes a control file (.aes/project.json) holding the approved specification;
  - creates a controlled Task (file scope, test command, budget, acceptance).

A real Coding Agent (dispatched through the Agent Host registry) then creates
ALL project files inside the approved directory under AES supervision.

The proposal is generated through the generic Model Provider registry when a
provider is configured; when no provider is configured (or the model call
fails) the service degrades to a deterministic, offline template so the feature
never blocks a fresh user. No brand-specific branch exists here.
"""

from __future__ import annotations

import json
import os
import re
import uuid
from pathlib import Path
from typing import Any

from aes_api.e3.contracts import ModelRequest

# ------------------------------------------------------------------- errors


class ProjectGenerationError(Exception):
    def __init__(self, code: str, message: str, status: int = 400) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status = status


# --------------------------------------------------- deterministic fallback


def _contains(prompt: str, *keywords: str) -> bool:
    lowered = prompt.lower()
    return any(k.lower() in lowered for k in keywords)


def _default_acceptance(name: str) -> list[str]:
    return [
        f"项目包含 {name} 的入口模块并可被导入/编译",
        "存在自动化测试文件且测试命令退出码为 0",
        "存在 README.md 说明如何运行与配置",
    ]


def _criteria_text(acceptance: list[Any]) -> str:
    """Render acceptance criteria (plain strings OR evidence-bound dicts)."""
    parts: list[str] = []
    for raw in acceptance or []:
        if isinstance(raw, dict):
            parts.append(str(raw.get("criterion") or raw.get("text") or "").strip())
        else:
            parts.append(str(raw).strip())
    return "; ".join(p for p in parts if p)


def _default_milestones() -> list[str]:
    return [
        "搭建项目骨架与依赖清单",
        "实现核心模块与数据模型",
        "实现 HTTP API（如适用）",
        "编写测试并确保通过",
        "补充 README / 容器化说明",
    ]


def deterministic_architecture(prompt: str) -> dict[str, Any]:
    """Offline, reviewable architecture proposal from keyword detection.

    Used when no Model Provider is configured or a model call fails. It still
    produces every section a real proposal would, so the approve/create flow is
    identical regardless of the source.
    """
    is_python = _contains(prompt, "python", "fastapi", "flask", "django", "pandas", "pydantic")
    is_node = _contains(prompt, "node", "typescript", "javascript", "react", "vue", "next")
    is_web = _contains(prompt, "api", "web", "http", "rest", "login", "auth", "登录", "注册")
    is_jwt = _contains(prompt, "jwt", "token", "认证", "鉴权", "登录", "auth")
    is_db = _contains(prompt, "postgres", "postgresql", "sqlite", "mysql", "database", "数据库")
    is_docker = _contains(prompt, "docker", "container", "容器", "部署")
    is_fastapi = _contains(prompt, "fastapi")

    if is_python:
        stack = ["python"]
        stack.append("fastapi" if is_fastapi else ("flask" if _contains(prompt, "flask") else "stdlib"))
        stack.append("uvicorn")
    elif is_node:
        stack = ["node", "typescript"]
    else:
        stack = ["python", "fastapi"]

    if is_jwt:
        stack.append("jwt")
    if is_db:
        stack.append("postgresql" if _contains(prompt, "postgres") else "sqlite")
    if is_docker:
        stack.append("docker")
    stack.append("pytest" if is_python else "vitest")

    pkg = "app"
    src = "src"
    main_file = f"{src}/{pkg}/main.py" if is_python else f"{src}/main.ts"
    test_file = "tests/test_smoke.py" if is_python else "tests/smoke.test.ts"

    modules: list[dict[str, str]] = [{"name": pkg, "purpose": "核心应用逻辑"}]
    if is_jwt:
        modules.append({"name": "auth", "purpose": "认证与授权（JWT 令牌）"})
    if is_db:
        modules.append({"name": "storage", "purpose": "数据访问与持久化"})
    modules.append({"name": "tests", "purpose": "自动化测试"})

    api: list[dict[str, str]] = []
    if is_web:
        api.append({"method": "GET", "path": "/health", "purpose": "健康检查"})
    if is_jwt:
        api.append({"method": "POST", "path": "/auth/register", "purpose": "注册用户"})
        api.append({"method": "POST", "path": "/auth/login", "purpose": "登录并签发 JWT"})

    implementation_steps = [
        "搭建项目骨架（包结构、依赖清单、入口模块）",
        "实现核心应用模块与数据模型",
    ]
    if is_jwt:
        implementation_steps.append("实现认证模块（密码哈希、JWT 签发与校验）")
    if is_db:
        implementation_steps.append("接入数据存储并编写访问层")
    if is_web:
        implementation_steps.append("实现 HTTP API 路由")
    implementation_steps.append("编写单元测试并确保全部通过")
    if is_docker:
        implementation_steps.append("提供 Dockerfile 与容器化说明")

    acceptance = [
        "项目包含依赖清单（pyproject.toml / package.json）并声明所选技术栈",
    ]
    if is_fastapi or is_web:
        acceptance.append("存在应用入口（src/app/main.py）且可编译（compileall exit 0）")
    if is_jwt:
        acceptance.append("包含 auth 模块：注册、登录与 JWT 签发/校验逻辑（代码含 jwt / login / register）")
    if is_db:
        acceptance.append("包含数据访问层（SQLAlchemy / 连接配置）")
    if is_docker:
        acceptance.append("包含 Dockerfile 与 docker-compose.yml")
    acceptance.append("包含自动化测试文件且测试命令退出码为 0")
    acceptance.append("包含 README.md 说明如何运行与配置")

    return {
        "goal": prompt.strip(),
        "tech_stack": stack,
        "modules": modules,
        "directory_structure": [
            main_file,
            f"{src}/{pkg}/__init__.py" if is_python else f"{src}/index.ts",
            test_file,
            "README.md",
            ".gitignore",
        ] + (["pyproject.toml"] if is_python else ["package.json"]),
        "data_models": [
            {"name": "User", "fields": [{"name": "id", "type": "int", "description": "主键"},
                                        {"name": "username", "type": "str", "description": "用户名"},
                                        {"name": "password_hash", "type": "str", "description": "密码哈希"}]}
        ] if is_jwt else [],
        "api_design": api,
        "security_plan": (["JWT 令牌鉴权", "密码单向哈希（不存明文）"] if is_jwt else []) + ["密钥经环境变量注入，不写死在源码"],
        "testing_plan": ["pytest 单元测试（离线、不访问真实网络）" if is_python else "vitest 单元测试"],
        "deployment_plan": ["Docker 容器化" if is_docker else "本地开发运行（无需部署）"],
        "implementation_steps": implementation_steps,
        "risks": [
            {"risk": "认证设计需要符合实际安全要求", "mitigation": "批准前请确认认证方案"},
            {"risk": "数据库选型影响迁移成本", "mitigation": "已按你的描述选择存储，可修改后重新生成"},
        ] if is_jwt or is_db else [],
        "open_questions": [
            "是否需要支持多用户与角色权限？",
            "是否需要提供 API 文档（如 OpenAPI）？",
        ],
        "milestones": _default_milestones(),
        "acceptance_criteria": acceptance,
    }


# --------------------------------------------------------- provider routing


_ARCHITECTURE_SYSTEM_PROMPT = """你是 AES Lab 的架构设计师。用户会用自然语言描述一个项目需求。
AES Lab 是治理平台，你的输出只是规格与计划，不包含任何代码实现细节以外的生成代码。
请输出一个 JSON 对象作为可审查的架构方案，只输出 JSON，不要包含其他文字。
JSON 结构必须严格包含以下字段：
{
  "goal": "项目目标",
  "tech_stack": ["技术栈，如 python/fastapi/jwt/postgresql"],
  "modules": [{"name": "模块名", "purpose": "职责"}],
  "directory_structure": ["相对路径文件"],
  "data_models": [{"name": "模型名", "fields": [{"name": "字段", "type": "类型", "description": "说明"}]}],
  "api_design": [{"method": "GET|POST|...", "path": "/path", "purpose": "用途"}],
  "security_plan": ["安全措施"],
  "testing_plan": ["测试方案"],
  "deployment_plan": ["部署方案"],
  "implementation_steps": ["实施步骤"],
  "risks": [{"risk": "风险", "mitigation": "应对"}],
  "open_questions": ["待确认项"],
  "milestones": ["里程碑，按阶段描述"],
  "acceptance_criteria": ["逐项可验证的验收标准，例如：存在 src/app/main.py 且可编译"]
}
"""


class ProjectGeneratorService:
    def __init__(self, product: Any) -> None:
        self.product = product

    # ------------------------------------------------------- architecture

    def generate_architecture(
        self, prompt: str, execution_profile_id: str = ""
    ) -> dict[str, Any]:
        """Produce a reviewable architecture proposal (spec only, no writes).

        Prefers a configured AES planning model (a model-service connection with
        purpose planning/any); falls back to the deterministic template when no
        planning model is usable or the call fails (degradation must never
        block the user, but it is never silent — the reason names the state).
        """
        if not prompt or not prompt.strip():
            raise ProjectGenerationError("PROMPT_REQUIRED", "请输入项目需求描述")
        prompt = prompt.strip()

        model_result = self._try_model_architecture(prompt, execution_profile_id)
        if model_result is not None:
            return model_result
        diagnosis = self.product.e3.planning_model_status()
        reason = (
            "未配置可用的 AES 规划模型，已使用内置模板生成。\n"
            "这不代表 Coding Agent 无法使用模型。\n"
            "你可以：1. 前往模型服务配置并测试；2. 明确选择使用内置模板；3. 取消生成。"
        )
        if diagnosis.get("failed_connections"):
            names = "、".join(
                f"{f.get('name', '')}（{f.get('status', '')}）"
                for f in diagnosis["failed_connections"]
            )
            reason += f"\n未就绪连接：{names}"
        return {
            "architecture": deterministic_architecture(prompt),
            "source": "template",
            "reason": reason,
            "planning_diagnosis": diagnosis,
        }

    @staticmethod
    def _best_connection(e3: Any) -> dict[str, Any] | None:
        connections = e3.repo.list_provider_connections()
        # Deterministic is offline/replay-only, never a real planning model.
        real = [c for c in connections if c.get("provider_type") != "deterministic"]
        for purpose in ("planning", "any"):
            for c in real:
                if (c.get("purpose") == purpose and c.get("enabled")
                        and c.get("status") == "CONFIGURED"):
                    return c
        for c in real:
            if c.get("is_default") and c.get("enabled") and c.get("status") == "CONFIGURED":
                return c
        return None

    def _resolve_planning_source(
        self, e3: Any, execution_profile_id: str
    ) -> dict[str, Any] | None:
        """Resolve the model source for architecture generation (S13 §3/§4).

        Preference: the execution profile's pinned connection -> the best
        planning/any connection -> the legacy single config (profile provider
        then any configured config).
        """
        profile = None
        if execution_profile_id:
            profile = e3.repo.get_execution_profile(execution_profile_id)
            conn_id = (profile or {}).get("provider_connection_id", "")
            if conn_id:
                connection = e3.repo.get_provider_connection(conn_id)
                if (connection and connection.get("enabled")
                        and connection.get("status") == "CONFIGURED"
                        and connection.get("provider_type") != "deterministic"):
                    return self._source_from_connection(connection)
        connection = self._best_connection(e3)
        if connection is not None:
            return self._source_from_connection(connection)
        if profile and profile.get("provider_type"):
            config = e3.repo.get_provider_config(profile["provider_type"])
            if config and config.get("status") == "CONFIGURED":
                return self._source_from_config(config)
        for config in e3.repo.list_provider_configs():
            if config.get("status") == "CONFIGURED":
                return self._source_from_config(config)
        return None

    @staticmethod
    def _source_from_connection(connection: dict[str, Any]) -> dict[str, Any]:
        return {
            "connection_id": connection["connection_id"],
            "provider_type": connection["provider_type"],
            "profile_id": connection.get("profile_id", ""),
            "base_url": connection.get("base_url", ""),
            "model": connection.get("model", ""),
            "secret_ref": connection.get("secret_ref", ""),
            "request_timeout": connection.get("request_timeout", 30),
        }

    @staticmethod
    def _source_from_config(config: dict[str, Any]) -> dict[str, Any]:
        return {
            "provider_type": config["provider_type"],
            "profile_id": config.get("profile_id", ""),
            "base_url": config.get("base_url", ""),
            "model": config.get("model", ""),
            "secret_ref": config.get("secret_ref", ""),
            "request_timeout": config.get("request_timeout", 30),
        }

    def _try_model_architecture(self, prompt: str, execution_profile_id: str) -> dict[str, Any] | None:
        e3 = self.product.e3
        source = self._resolve_planning_source(e3, execution_profile_id)
        if source is None or not source.get("base_url") or not source.get("model"):
            return None
        adapter = e3.providers.get(source["provider_type"])
        try:
            response = adapter.create_completion(
                ModelRequest(
                    model=source["model"],
                    messages=[
                        {"role": "system", "content": _ARCHITECTURE_SYSTEM_PROMPT},
                        {"role": "user", "content": f"项目需求：\n{prompt}"},
                    ],
                    max_tokens=1400,
                    temperature=0.2,
                    base_url=source.get("base_url", ""),
                    secret_ref=source.get("secret_ref", ""),
                    api_key=e3._resolve_secret(source.get("secret_ref", "")),
                    request_timeout=source.get("request_timeout", 30),
                )
            )
        except Exception:  # noqa: BLE001 - degrade to template, never block
            return None
        architecture = _parse_architecture(response.content)
        if architecture is None:
            return None
        return {
            "architecture": architecture,
            "source": "model",
            "reason": "已由配置的模型服务生成。",
            "provider_type": source["provider_type"],
            "profile_id": source.get("profile_id", ""),
            "connection_id": source.get("connection_id", ""),
        }

    # ------------------------------------------------------------ creation

    def create_project(
        self,
        prompt: str,
        architecture: dict[str, Any],
        target_path: str,
        execution_profile_id: str = "",
        test_command: str = "",
        python_runtime: str = "",
    ) -> dict[str, Any]:
        """Create a CONTROLLED TASK for the approved architecture.

        Called only after the user approves the architecture. AES creates the
        workspace, writes only the .aes/project.json control metadata and a
        controlled Task; a real Coding Agent then creates ALL project files in
        the approved directory under supervision. AES never writes business code.
        It never commits/pushes and never touches global configuration.
        """
        if not prompt or not prompt.strip():
            raise ProjectGenerationError("PROMPT_REQUIRED", "缺少项目需求")
        if not architecture or not isinstance(architecture, dict):
            raise ProjectGenerationError("ARCHITECTURE_REQUIRED", "缺少已批准的架构方案")
        # The workspace is owned by AES; ensure it exists so a target under it
        # can be validated and created without requiring pre-existing dirs.
        self.product.dirs.workspace.mkdir(parents=True, exist_ok=True)
        root = self._validate_target_path(target_path)
        root.mkdir(parents=False, exist_ok=True)

        # AES writes ONLY control metadata, never business code.
        control_dir = root / ".aes"
        control_dir.mkdir(parents=True, exist_ok=True)
        runtime = {}
        if python_runtime and python_runtime.strip():
            # A project-specified interpreter: the packaged test executor and
            # the Coding Agent resolver consult this FIRST (S13 §5), so the
            # project can pin the exact Python its tests must run under.
            runtime["python"] = python_runtime.strip()
        (control_dir / "project.json").write_text(
            json.dumps(
                {
                    "spec": architecture,
                    "prompt": prompt,
                    "status": "AWAITING_AGENT",
                    "created_by": "aes-governance",
                    "source": architecture.get("source", "template"),
                    "runtime": runtime,
                },
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf-8",
        )

        project = self._register_project(root, architecture)
        project_id = project["project_id"]

        test_command = test_command or self._derive_test_command(architecture)
        acceptance = architecture.get("acceptance_criteria") or []
        milestones = architecture.get("milestones") or []
        first_step = (architecture.get("implementation_steps") or [""])[0]

        # Controlled Task: file scope is the whole approved project tree, the
        # control file is protected, and acceptance criteria ride in the goal.
        stack_text = ", ".join(str(s) for s in (architecture.get("tech_stack") or []))
        module_text = ", ".join(str(m.get("name", "")) for m in (architecture.get("modules") or []))
        api_pairs = [
            f"{a.get('method')} {a.get('path')}" for a in (architecture.get("api_design") or [])
        ]
        api_text = ", ".join(api_pairs)
        steps_text = "; ".join(str(s) for s in (architecture.get("implementation_steps") or []))
        acceptance_text = _criteria_text(acceptance)
        task = self.product.e3.create_task(
            project_id=project_id,
            title=f"创建项目：{root.name}（{first_step}）",
            goal=(
                "依据已批准架构在项目目录中创建完整项目。\n\n"
                f"项目需求：{prompt.strip()}\n"
                f"技术栈：{stack_text}\n"
                f"模块：{module_text}\n"
                f"API：{api_text}\n"
                f"实施步骤：{steps_text}\n"
                f"验收标准：{acceptance_text}\n\n"
                "创建项目所必需的全部文件（含 pyproject.toml / package.json、源码、测试、"
                "README、Dockerfile 等）。禁止修改 .aes/ 控制文件，禁止 git commit / git push。"
            ),
            files_allowed=["**"],
            files_forbidden=[".aes", ".aes/", "*.pyc", "__pycache__"],
            test_command=test_command,
            acceptance_criteria=acceptance,
            max_rounds=3,
        )
        return {
            "project": project,
            "task": task,
            "milestones": milestones,
            "acceptance_criteria": acceptance,
        }

    def _register_project(self, root: Path, architecture: dict[str, Any]) -> dict[str, Any]:
        from aes_inspector.service import InspectorService

        inspector = InspectorService(self._inspector_repo())
        try:
            result = inspector.inspect(str(root))
            project_id = result["project_id"]
        except Exception:  # noqa: BLE001 - an empty dir may not scan; derive id
            project_id = "PRJ-" + uuid.uuid4().hex[:12].upper()
        self._inspector_repo().upsert_project(
            project_id,
            name=root.name,
            root_ref=root.name,
            root_path=str(root),
        )
        return {
            "project_id": project_id,
            "name": root.name,
            "path": str(root),
            "detected_stack": ", ".join(
                str(s) for s in (architecture.get("tech_stack") or [])[:5]
            ),
        }

    @staticmethod
    def _derive_test_command(architecture: dict[str, Any]) -> str:
        stack = [str(s).lower() for s in (architecture.get("tech_stack") or [])]
        if "python" in stack or "fastapi" in stack:
            # Objective gate for a freshly created project: the source and tests
            # must compile. pytest may require deps that are not yet installed.
            return "python -m compileall -q src tests"
        return "python -m compileall -q src tests"

    def _validate_target_path(self, raw: str) -> Path:
        if not raw or not raw.strip():
            raise ProjectGenerationError("TARGET_PATH_REQUIRED", "请输入项目创建目录")
        path = Path(raw.strip()).expanduser().resolve()
        if path.exists() and not path.is_dir():
            raise ProjectGenerationError("TARGET_PATH_NOT_DIR", "目标路径已存在但不是目录")
        parent = path.parent
        if not parent.exists():
            raise ProjectGenerationError("TARGET_PARENT_MISSING", f"父目录不存在：{parent}")
        if not os.access(parent, os.W_OK):
            raise ProjectGenerationError("TARGET_PARENT_NOT_WRITABLE", "父目录不可写")
        if _is_forbidden_root(path):
            raise ProjectGenerationError("TARGET_PATH_FORBIDDEN", "不允许在系统或用户主目录创建项目")
        if self._is_within_aes_dirs(path):
            raise ProjectGenerationError(
                "TARGET_PATH_AES_DATA",
                "不允许在 AES 安装/数据目录内创建项目；请使用用户工作区或其他独立目录。",
            )
        if path.exists() and any(path.iterdir()):
            raise ProjectGenerationError("TARGET_NOT_EMPTY", "目标目录非空，请选择空目录")
        return path

    def _is_within_aes_dirs(self, path: Path) -> bool:
        dirs = self.product.dirs
        workspace = getattr(dirs, "workspace", None)
        if workspace is not None and (path == workspace or path.is_relative_to(workspace)):
            return False
        protected = [
            dirs.install, dirs.config, dirs.cache, dirs.logs, dirs.artifacts,
            dirs.backups, dirs.runtime, dirs.updates, dirs.temporary, dirs.data,
        ]
        for base in protected:
            if path == base or path.is_relative_to(base):
                return True
        return False

    # ------------------------------------------------------------- helpers

    def _inspector_repo(self):
        from aes_inspector.storage.repository import InspectorRepository

        return InspectorRepository(self.product.validator.handle)

    def workspace(self) -> str:
        ws = self.product.dirs.workspace
        ws.mkdir(parents=True, exist_ok=True)
        return str(ws)


def _is_forbidden_root(path: Path) -> bool:
    if path == path.anchor:
        return True
    if path == Path.home():
        return True
    system_roots: list[Path] = []
    for env in ("WINDIR", "ProgramFiles", "ProgramFiles(x86)"):
        value = os.environ.get(env)
        if value:
            system_roots.append(Path(value).resolve())
    for base in system_roots:
        if path == base or path.is_relative_to(base):
            return True
    return False


def _parse_architecture(content: str) -> dict[str, Any] | None:
    text = content.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        start, end = text.find("{"), text.rfind("}")
        if start < 0 or end < start:
            return None
        try:
            data = json.loads(text[start : end + 1])
        except json.JSONDecodeError:
            return None
    if not isinstance(data, dict):
        return None
    normalized: dict[str, Any] = {"goal": str(data.get("goal", "")).strip()}
    for key in (
        "tech_stack", "modules", "directory_structure", "data_models",
        "api_design", "security_plan", "testing_plan", "deployment_plan",
        "implementation_steps", "risks", "open_questions", "milestones",
        "acceptance_criteria",
    ):
        value = data.get(key, [])
        normalized[key] = value if isinstance(value, list) else []
    if not normalized["goal"]:
        return None
    # Guarantee the governance sections exist even if the model omitted them.
    if not normalized.get("milestones"):
        normalized["milestones"] = _default_milestones()
    if not normalized.get("acceptance_criteria"):
        normalized["acceptance_criteria"] = _default_acceptance("app")
    return normalized
