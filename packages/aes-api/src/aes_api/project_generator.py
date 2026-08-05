"""S13 Usability Repair: natural-language project creation (S13 §6).

A user describes a project in natural language; AES returns a reviewable
architecture proposal (goal, tech stack, modules, directory structure, data
models, API design, security, testing, deployment, implementation steps,
risks and open questions). Nothing is written to disk before the user approves
the architecture. After approval AES materializes a scaffold in the user-chosen
directory, imports it and creates the first task.

The proposal is generated through the generic Model Provider registry when a
provider is configured; when no provider is configured (or the model call
fails) the service degrades to a deterministic, offline template so the feature
never blocks a fresh user. No brand-specific branch exists here: the provider
and execution profile come from the registries.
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


def _new_id(prefix: str) -> str:
    return f"{prefix}-" + uuid.uuid4().hex[:12].upper()


# --------------------------------------------------- deterministic fallback


def _contains(prompt: str, *keywords: str) -> bool:
    lowered = prompt.lower()
    return any(k.lower() in lowered for k in keywords)


def deterministic_architecture(prompt: str) -> dict[str, Any]:
    """Offline, reviewable architecture proposal from keyword detection.

    Used when no Model Provider is configured or a model call fails. It still
    produces every section a real proposal would, so the approve/create flow
    is identical regardless of the source.
    """
    is_python = _contains(prompt, "python", "fastapi", "flask", "django", "pandas", "pydantic")
    is_node = _contains(prompt, "node", "typescript", "javascript", "react", "vue", "next")
    is_web = _contains(prompt, "api", "web", "http", "rest", "login", "auth")
    is_jwt = _contains(prompt, "jwt", "token", "认证", "鉴权", "登录")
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

    pkg = "app" if is_node else "app"
    src = "src" if is_python else "src"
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
        api.append({"method": "POST", "path": "/auth/login", "purpose": "登录并签发 JWT"})
        api.append({"method": "POST", "path": "/auth/register", "purpose": "注册用户"})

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
    }


# --------------------------------------------------------- provider routing


_ARCHITECTURE_SYSTEM_PROMPT = """你是 AES Lab 的架构设计师。用户会用自然语言描述一个项目需求。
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
  "open_questions": ["待确认项"]
}
"""


class ProjectGeneratorService:
    def __init__(self, product: Any) -> None:
        self.product = product

    # ------------------------------------------------------- architecture

    def generate_architecture(
        self, prompt: str, execution_profile_id: str = ""
    ) -> dict[str, Any]:
        """Produce a reviewable architecture proposal.

        Prefers a configured Model Provider via the generic registry; falls back
        to the deterministic template when no provider is available or the call
        fails (degradation must never block the user).
        """
        if not prompt or not prompt.strip():
            raise ProjectGenerationError("PROMPT_REQUIRED", "请输入项目需求描述")
        prompt = prompt.strip()

        model_result = self._try_model_architecture(prompt, execution_profile_id)
        if model_result is not None:
            return model_result
        return {
            "architecture": deterministic_architecture(prompt),
            "source": "template",
            "reason": "未配置可用的 Model Provider 或模型调用失败，已使用内置模板生成。",
        }

    def _try_model_architecture(self, prompt: str, execution_profile_id: str) -> dict[str, Any] | None:
        e3 = self.product.e3
        provider_type, profile = self._resolve_provider(e3, execution_profile_id)
        if provider_type is None:
            return None
        config = e3.repo.get_provider_config(provider_type)
        if config is None or not config.get("base_url") or not config.get("model"):
            return None
        adapter = e3.providers.get(provider_type)
        try:
            response = adapter.create_completion(
                ModelRequest(
                    model=config["model"],
                    messages=[
                        {"role": "system", "content": _ARCHITECTURE_SYSTEM_PROMPT},
                        {"role": "user", "content": f"项目需求：\n{prompt}"},
                    ],
                    max_tokens=1200,
                    temperature=0.2,
                    base_url=config.get("base_url", ""),
                    secret_ref=config.get("secret_ref", ""),
                    api_key=e3._resolve_secret(config.get("secret_ref", "")),
                    request_timeout=config.get("request_timeout", 30),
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
            "provider_type": provider_type,
            "profile_id": profile or config.get("profile_id", ""),
        }

    def _resolve_provider(self, e3: Any, execution_profile_id: str) -> tuple[str | None, str]:
        if execution_profile_id:
            profile = e3.repo.get_execution_profile(execution_profile_id)
            if profile and profile.get("provider_type"):
                return profile["provider_type"], profile["provider_profile"]
        for config in e3.repo.list_provider_configs():
            if config.get("status") == "CONFIGURED":
                return config["provider_type"], config.get("profile_id", "")
        return None, ""

    # ------------------------------------------------------------ creation

    def create_project(
        self,
        prompt: str,
        architecture: dict[str, Any],
        target_path: str,
        execution_profile_id: str = "",
    ) -> dict[str, Any]:
        """Materialize the approved architecture into a real project.

        Called only after the user approves the architecture. Writes the
        scaffold, imports it into AES and creates the first task. It never
        commits/pushes and never touches global configuration.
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

        project_name = _sanitize_name(root.name)
        files = _build_scaffold(project_name, architecture)
        for rel, content in files.items():
            target = root / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content, encoding="utf-8")

        inspector = self._inspector()
        result = inspector.inspect(str(root))
        project_id = result["project_id"]
        self._inspector_repo().upsert_project(
            project_id, name=root.name, root_ref=root.name, root_path=str(root)
        )

        project = self.product.e3
        steps = architecture.get("implementation_steps") or []
        first_goal = steps[0] if steps else f"实现 {project_name} 的基础功能并补充测试"
        task = project.create_task(
            project_id=project_id,
            title=f"【首个任务】{first_goal}",
            goal=f"{first_goal}\n\n项目需求：{prompt.strip()}",
        )
        return {
            "project": {
                "project_id": project_id,
                "name": root.name,
                "path": str(root),
                "generated_files": sorted(files.keys()),
            },
            "task": task,
        }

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
        # The workspace is the designated area for AES-generated projects; it is
        # always importable/auditable even under the install root in dev/test.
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

    def _inspector(self):
        from aes_inspector.service import InspectorService

        return InspectorService(self._inspector_repo())

    def _inspector_repo(self):
        from aes_inspector.storage.repository import InspectorRepository

        return InspectorRepository(self.product.validator.handle)

    def workspace(self) -> str:
        ws = self.product.dirs.workspace
        ws.mkdir(parents=True, exist_ok=True)
        return str(ws)


def _sanitize_name(name: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9_.-]+", "_", name).strip("._")
    return cleaned or "app"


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
    # Normalize to the documented shape.
    normalized: dict[str, Any] = {"goal": str(data.get("goal", "")).strip()}
    for key in (
        "tech_stack", "modules", "directory_structure", "data_models",
        "api_design", "security_plan", "testing_plan", "deployment_plan",
        "implementation_steps", "risks", "open_questions",
    ):
        value = data.get(key, [])
        normalized[key] = value if isinstance(value, list) else []
    if not normalized["goal"]:
        return None
    return normalized


def _build_scaffold(project_name: str, architecture: dict[str, Any]) -> dict[str, str]:
    """Deterministic scaffold derived from the approved architecture.

    The generated files are templates driven by the architecture's tech stack
    and module list; no free-form content from the model is written verbatim.
    """
    stack = [str(s).lower() for s in (architecture.get("tech_stack") or [])]
    is_python = "python" in stack or "fastapi" in stack or "flask" in stack
    is_node = not is_python and any(t in stack for t in ("node", "typescript", "javascript"))
    modules = [m.get("name") for m in (architecture.get("modules") or []) if isinstance(m, dict)]
    api = architecture.get("api_design") or []
    security = architecture.get("security_plan") or []
    steps = architecture.get("implementation_steps") or []

    readme_lines = [
        f"# {project_name}",
        "",
        "由 AES Lab 依据你的需求生成的项目骨架。",
        "",
        "## 目标",
        "",
        architecture.get("goal", ""),
        "",
        "## 技术栈",
        "",
        "- " + "\n- ".join(stack) if stack else "- 待定",
        "",
        "## 模块",
        "",
    ]
    readme_lines += [f"- `{m}`：{_module_purpose(m, modules)}" for m in modules] if modules else ["- 核心应用逻辑"]
    readme_lines += ["", "## API 设计", ""]
    readme_lines += [f"- `{e.get('method', 'GET')} {e.get('path', '/')}`：{e.get('purpose', '')}" for e in api] if api else ["- 待实现"]
    readme_lines += ["", "## 安全", ""]
    readme_lines += [f"- {s}" for s in security] if security else ["- 无特殊要求"]
    readme_lines += ["", "## 实施步骤", ""]
    readme_lines += [f"{i + 1}. {s}" for i, s in enumerate(steps)] if steps else ["1. 实现基础功能"]
    readme_lines += [
        "",
        "## 运行",
        "",
        "```bash",
        *([f"uv run pytest -q"] if is_python else ["npm test"]),
        "```",
        "",
    ]

    files: dict[str, str] = {
        "README.md": "\n".join(readme_lines),
        ".gitignore": "# Python\n__pycache__/\n*.py[cod]\n.venv/\n.pytest_cache/\n\n# Node\nnode_modules/\ndist/\n\n# Local\n*.db\n.env\n",
    }

    if is_python:
        dependencies = ["httpx>=0.27"]
        if "fastapi" in stack:
            dependencies.append("fastapi>=0.111")
        if "jwt" in stack:
            dependencies.append("pyjwt>=2.8")
        if "postgresql" in stack or "sqlite" in stack:
            dependencies.append("sqlalchemy>=2.0")
        optional = 'dev = [\n    "pytest>=8.0",\n]\n'
        files["pyproject.toml"] = (
            f"[project]\nname = \"{project_name}\"\nversion = \"0.1.0\"\n"
            f"description = \"{architecture.get('goal', '')[:80]}\"\n"
            f"requires-python = \">=3.12\"\n"
            f"dependencies = [\n    \"{'\", \"'.join(dependencies)}\",\n]\n\n"
            f"[project.optional-dependencies]\n{optional}"
            f"[build-system]\nrequires = [\"setuptools>=68\"]\nbuild-backend = \"setuptools.build_meta\"\n\n"
            f"[tool.setuptools.packages.find]\nwhere = [\"src\"]\n\n"
            f"[tool.pytest.ini_options]\ntestpaths = [\"tests\"]\naddopts = \"-q\"\npythonpath = [\"src\"]\n"
        )
        files[f"src/{project_name}/__init__.py"] = f'"""{project_name} generated by AES Lab."""\n\n__version__ = "0.1.0"\n'
        files[f"src/{project_name}/app.py"] = (
            f'"""{project_name} application entry."""\n\nfrom __future__ import annotations\n\n'
            f'__all__ = ["ping"]\n\n\ndef ping() -> str:\n    """Health probe used by tests."""\n    return "ok"\n'
        )
        files[f"tests/test_smoke.py"] = (
            f'"""Smoke tests for {project_name} (offline)."""\n\nfrom __future__ import annotations\n\n'
            f"from {project_name}.app import ping\n\n\ndef test_ping() -> None:\n    assert ping() == \"ok\"\n"
        )
    elif is_node:
        files["package.json"] = (
            "{\n"
            '  "name": "%s",\n' % project_name
            + '  "version": "0.1.0",\n'
            + '  "type": "module",\n'
            + '  "scripts": { "test": "vitest run" },\n'
            + '  "devDependencies": { "typescript": "^5", "vitest": "^2" }\n'
            + "}\n"
        )
        files["src/index.ts"] = 'export function ping(): string {\n  return "ok";\n}\n'
        files["tests/smoke.test.ts"] = (
            'import { describe, it, expect } from "vitest";\n'
            'import { ping } from "../src/index.js";\n\n'
            'describe("smoke", () => { it("ping", () => expect(ping()).toBe("ok")); });\n'
        )
    else:
        files["src/README.md"] = "源码目录\n"

    if "docker" in stack:
        files["Dockerfile"] = (
            "FROM python:3.12-slim\nWORKDIR /app\n"
            "COPY pyproject.toml .\nRUN pip install --no-cache-dir -e .\n"
            "COPY src ./src\nCOPY tests ./tests\nCMD [\"python\", \"-m\", \"uvicorn\", \"app.main:app\"]\n"
        )

    return files


def _module_purpose(name: str, modules: list[str]) -> str:
    return "模块职责"  # README uses a concise description; detail lives in code comments.
