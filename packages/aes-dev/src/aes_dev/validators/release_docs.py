"""Release documentation gates (Stable Release Hardening).

Validates the user-facing release documentation:
* Markdown file links and in-page anchors
* every ``aes`` / ``aes-lab`` command mentioned exists in the CLI
* release asset names, product version and compatibility status consistency
* no absolute workspace paths and no secrets
* README navigation coverage
* fenced code block formatting
"""

from __future__ import annotations

import json
import re
from pathlib import Path

RELEASE_DOC_FILES = (
    "README.md",
    "README.zh-CN.md",
    "docs/QUICKSTART.zh-CN.md",
    "docs/FIRST-RUN.md",
    "docs/CLAUDE-CODE-MIMO-SETUP.md",
    "docs/EXAMPLE-WORKFLOW.md",
    "docs/TROUBLESHOOTING.md",
    "docs/getting-started/installation.md",
    "docs/getting-started/first-run.md",
    "docs/getting-started/quick-start.md",
    "docs/getting-started/portable-mode.md",
    "docs/user-guide/project-audit.md",
    "docs/user-guide/runtime-evaluation.md",
    "docs/user-guide/project-migration.md",
    "docs/user-guide/mcp-and-coding-agents.md",
    "docs/integrations/cursor.md",
    "docs/integrations/claude-code.md",
    "docs/integrations/codex.md",
    "docs/operations/backup-and-restore.md",
    "docs/operations/update-and-rollback.md",
    "docs/operations/uninstall.md",
    "docs/troubleshooting/startup.md",
    "docs/troubleshooting/web-session.md",
    "docs/troubleshooting/coding-agent-detection.md",
)

ALLOWED_ASSET_NAMES = {
    "AES-Lab-1.0.0-win-x64-setup.exe",
    "AES-Lab-1.0.0-win-x64-portable.zip",
    "AES-Lab-1.0.0-rc.3-win-x64-setup.exe",
    "AES-Lab-1.0.0-rc.3-win-x64-portable.zip",
    # RC4 (E1/E2/E3 experience builds): standard and stage-labeled artifact names.
    "AES-Lab-1.0.0-rc.4-win-x64-setup.exe",
    "AES-Lab-1.0.0-rc.4-win-x64-portable.zip",
    "AES-Lab-1.0.0-rc.4-E1-win-x64-setup.exe",
    "AES-Lab-1.0.0-rc.4-E1-win-x64-portable.zip",
    "AES-Lab-1.0.0-rc.4-E2-win-x64-setup.exe",
    "AES-Lab-1.0.0-rc.4-E2-win-x64-portable.zip",
    "AES-Lab-1.0.0-rc.4-E3-win-x64-setup.exe",
    "AES-Lab-1.0.0-rc.4-E3-win-x64-portable.zip",
    "AES-Lab-1.0.0-rc.4-U1-win-x64-setup.exe",
    "AES-Lab-1.0.0-rc.4-U1-win-x64-portable.zip",
}

ALLOWED_TOP_LEVEL_INSTALL_DIRS = ("%LOCALAPPDATA%\\Programs\\AES-Lab",)

LINK_RE = re.compile(r"\[[^\]]*\]\(([^)]+)\)")
INLINE_CODE_RE = re.compile(r"`([^`]+)`")
ABS_PATH_RE = re.compile(
    r"(?i)([a-z]:\\\\[^\\\s]+|/home/|/Users/|D:\\product|C:\\Users)"
)
SECRET_PATTERNS = (
    re.compile(r"BEGIN (RSA |EC |OPENSSH )?PRIVATE KEY"),
    re.compile(r"ghp_[A-Za-z0-9]{20,}"),
    re.compile(r"api_key\s*[:=]\s*['\"]?[A-Za-z0-9_-]{12,}"),
    re.compile(r"\bsk-[A-Za-z0-9]{20,}"),
)


def _slugify(heading: str) -> str:
    slug = heading.strip().lower()
    slug = re.sub(r"[^a-z0-9\u4e00-\u9fff \-]", "", slug)
    slug = slug.replace(" ", "-")
    return slug


def _heading_anchors(text: str) -> set[str]:
    anchors: set[str] = set()
    for match in re.finditer(r"^#{1,6}\s+(.+)$", text, re.MULTILINE):
        anchors.add(_slugify(match.group(1)))
    return anchors


def _cli_command_paths() -> set[str] | None:
    try:
        from typer.models import DefaultPlaceholder

        from aes_cli.cli import app
    except Exception:  # pragma: no cover - aes-cli unavailable
        return None
    paths: set[str] = set()

    def walk(node, prefix: str) -> None:
        for group in getattr(node, "registered_groups", []):
            name = getattr(group, "name", "") or ""
            typer_node = getattr(group, "typer_instance", None)
            if typer_node is None:
                continue
            path = f"{prefix} {name}".strip()
            walk(typer_node, path)
        for registered in getattr(node, "registered_commands", []):
            name = getattr(registered, "name", "") or ""
            path = f"{prefix} {name}".strip()
            paths.add(path)
        info = getattr(node, "info", None)
        callback = getattr(info, "callback", None) if info is not None else None
        registered_callback = getattr(node, "registered_callback", None)
        callback_set = (
            (callback is not None and not isinstance(callback, DefaultPlaceholder))
            or (registered_callback is not None)
        )
        if prefix and callback_set:
            paths.add(prefix)

    walk(app, "")
    return paths


def _iter_doc_files(root: Path):
    for rel in RELEASE_DOC_FILES:
        path = root / rel
        if not path.exists():
            yield path, ""
            continue
        try:
            yield path, path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            yield path, f"__UNREADABLE__ {exc}"


def validate_release_docs(root: Path) -> list[str]:
    errors: list[str] = []
    command_paths = _cli_command_paths()
    if command_paths is None:
        errors.append("aes-cli unavailable: cannot validate CLI command references")

    for path, text in _iter_doc_files(root):
        if not text:
            errors.append(f"{path}: missing")
            continue
        if text.startswith("__UNREADABLE__"):
            errors.append(f"{path}: unreadable")
            continue

        # --- link / anchor checks -------------------------------------------
        anchors = _heading_anchors(text)
        for match in LINK_RE.finditer(text):
            target = match.group(1).strip()
            if target.startswith("<") and target.endswith(">"):
                target = target[1:-1]
            if any(
                target.lower().startswith(prefix)
                for prefix in ("http://", "https://", "mailto:", "aes://", "urn:", "<http", "<https")
            ):
                continue
            if target.startswith("#"):
                if _slugify(target[1:]) not in anchors:
                    errors.append(f"{path}: broken anchor -> {target}")
                continue
            file_part, _, anchor = target.partition("#")
            resolved = (path.parent / file_part).resolve()
            if not resolved.exists():
                errors.append(f"{path}: broken link -> {target}")
            elif anchor and not _anchor_exists(resolved, anchor):
                errors.append(f"{path}: broken anchor -> {target}")

        # --- CLI command existence / --help consistency ---------------------
        if command_paths is not None:
            for line in text.splitlines():
                stripped = line.strip()
                if not (stripped.startswith("aes ") or stripped.startswith("aes-lab ")):
                    continue
                tokens = stripped.split()
                if tokens[0] == "aes-lab":
                    tokens = tokens[1:]
                else:
                    tokens = tokens[1:]
                if not tokens:
                    continue
                matched = False
                for width in range(len(tokens), 0, -1):
                    candidate = " ".join(tokens[:width])
                    if candidate in command_paths:
                        matched = True
                        break
                if not matched:
                    errors.append(f"{path}: unknown CLI command -> {stripped}")

        # --- release asset names --------------------------------------------
        for name in re.findall(r"AES-Lab-[\w.\-]+\.(?:exe|zip)", text):
            if name not in ALLOWED_ASSET_NAMES:
                errors.append(f"{path}: unknown release asset name -> {name}")

        # --- product version -------------------------------------------------
        if "1.0.0" not in text:
            errors.append(f"{path}: product version 1.0.0 not mentioned")
        if re.search(
            r"v1\.0\.0[^-\w]*?(已发布|已推送|已上传|released|published|is available)",
            text,
            re.IGNORECASE,
        ):
            errors.append(f"{path}: v1.0.0 tag reference is not allowed (not released)")

        # --- absolute path / secret scan -------------------------------------
        for match in ABS_PATH_RE.finditer(text):
            errors.append(f"{path}: absolute path reference -> {match.group(0)}")
        for pattern in SECRET_PATTERNS:
            if pattern.search(text):
                errors.append(f"{path}: secret-like content -> {pattern.pattern}")

        # --- fenced code blocks ----------------------------------------------
        fences = [m.start() for m in re.finditer(r"^```", text, re.MULTILINE)]
        if len(fences) % 2 != 0:
            errors.append(f"{path}: unbalanced code fences")
        for index in range(0, len(fences) - 1, 2):
            opening = text[fences[index] : text.index("\n", fences[index])].strip()
            if opening == "```":
                errors.append(f"{path}: fenced code block without language tag")

    # --- README navigation ---------------------------------------------------
    readme = root / "README.md"
    if readme.exists():
        readme_text = readme.read_text(encoding="utf-8")
        required_en = (
            "what", "feature", "platform", "download", "installer", "portable",
            "python", "node", "first", "audit", "coding agent", "limitation",
            "backup", "uninstall",
        )
        lower = readme_text.lower()
        for keyword in required_en:
            if keyword not in lower:
                errors.append(f"README.md: missing navigation keyword -> {keyword}")

    readme_zh = root / "README.zh-CN.md"
    if readme_zh.exists():
        readme_zh_text = readme_zh.read_text(encoding="utf-8")
        required_zh = (
            "是什么", "功能", "平台", "下载", "安装", "便携", "Python", "Node",
            "首次", "Audit", "Coding Agent", "限制", "备份", "卸载",
        )
        for keyword in required_zh:
            if keyword not in readme_zh_text:
                errors.append(f"README.zh-CN.md: missing navigation keyword -> {keyword}")

    # --- compatibility status consistency ------------------------------------
    compatibility = root / "dist" / "standalone" / "AES-Lab-1.0.0-win-x64" / "compatibility-manifest.json"
    if compatibility.exists():
        manifest = json.loads(compatibility.read_text(encoding="utf-8"))
        for host, info in manifest.get("coding_agent_hosts", {}).items():
            status = info.get("status", "")
            for path, text in _iter_doc_files(root):
                if host in text and status in ("FIXTURE_VERIFIED_ONLY", "RUNTIME_VERIFIED"):
                    claimed = re.search(rf"{host}[^#\n]*?({status})", text)
                    if claimed and claimed.group(1) != status:
                        errors.append(f"{path}: host status inconsistent with manifest")

    return errors


def _anchor_exists(target_file: Path, anchor: str) -> bool:
    try:
        text = target_file.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return False
    return _slugify(anchor) in _heading_anchors(text)
