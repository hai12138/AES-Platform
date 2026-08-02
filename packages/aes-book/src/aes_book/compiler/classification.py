"""Traceable Source File classification (not extension-only)."""

from __future__ import annotations

import re
from pathlib import PurePosixPath

from aes_book.compiler.model import FileClass
from aes_book.model import FileManifestEntry
from aes_book.policy.ai_agent_book import BookSourcePolicy

CHAPTER_FILE_RE = re.compile(r"^(chapter\d+|introduction|afterword|preface|foreword)\.md$")
EXPERIMENT_ROOT_RE = re.compile(r"^chapter\d+$")
README_BASENAME_RE = re.compile(r"^README(\..*)?$", re.IGNORECASE)

CODE_EXTENSIONS = {
    ".py", ".pyw", ".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs", ".rs", ".go",
    ".java", ".kt", ".c", ".h", ".cpp", ".hpp", ".cc", ".cs", ".sh", ".bash",
    ".zsh", ".ps1", ".lua", ".rb", ".php", ".swift", ".scala", ".sql", ".r", ".m",
}
CONFIG_EXTENSIONS = {
    ".json", ".yaml", ".yml", ".toml", ".ini", ".cfg", ".conf", ".lock",
    ".env", ".properties", ".xml", ".editorconfig",
}
IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp", ".ico", ".avif"}
DIAGRAM_EXTENSIONS = {".svg", ".mmd", ".drawio", ".puml", ".dot", ".plantuml"}
DOCUMENT_EXTENSIONS = {".tex", ".rst", ".adoc", ".pdf", ".txt", ".html", ".htm"}
GENERATED_PATH_MARKERS = (
    "node_modules/",
    "dist/",
    "build/",
    ".venv/",
    "vendor/",
    "__pycache__/",
    ".next/",
    ".nuxt/",
    "target/",
)
LICENSE_BASENAMES = ("LICENSE", "LICENSE.MD", "LICENSE.TXT", "LICENSE.RST", "COPYING")
NOTICE_BASENAMES = ("NOTICE", "NOTICE.MD", "NOTICE.TXT")


def classify_file(
    rel_path: str,
    entry: FileManifestEntry,
    policy: BookSourcePolicy,
) -> tuple[FileClass, str]:
    """Return (FileClass, human-readable reason) — never extension-only."""
    normalized = rel_path.replace("\\", "/")
    name = PurePosixPath(normalized).name
    upper_name = name.upper()
    suffix = PurePosixPath(normalized).suffix.lower()

    for marker in GENERATED_PATH_MARKERS:
        if marker in normalized:
            return FileClass.GENERATED, f"path marker:{marker}"
    if entry.is_translation:
        return FileClass.TRANSLATION, "policy:is_translation"
    if normalized in policy.status_file_candidates:
        return FileClass.EXPERIMENT_STATUS, "path:status_file_candidates"
    if upper_name in LICENSE_BASENAMES:
        return FileClass.LICENSE, "basename:LICENSE/COPYING"
    if upper_name in NOTICE_BASENAMES:
        return FileClass.NOTICE, "basename:NOTICE"

    parts = normalized.split("/")
    if len(parts) >= 2 and EXPERIMENT_ROOT_RE.match(parts[0]) and README_BASENAME_RE.match(name):
        return FileClass.EXPERIMENT_README, "path:experiment_root+basename:README"

    if entry.is_canonical and CHAPTER_FILE_RE.match(name):
        return FileClass.BOOK_CHAPTER, "path:canonical+filename:chapter|introduction|afterword"
    if suffix in CODE_EXTENSIONS:
        return FileClass.CODE, f"extension:{suffix}"
    if suffix in CONFIG_EXTENSIONS:
        return FileClass.CONFIGURATION, f"extension:{suffix}"
    if suffix in IMAGE_EXTENSIONS:
        return FileClass.IMAGE, f"extension:{suffix}"
    if suffix in DIAGRAM_EXTENSIONS:
        return FileClass.DIAGRAM, f"extension:{suffix}"
    if entry.is_canonical and (suffix == ".md" or suffix in DOCUMENT_EXTENSIONS):
        return FileClass.BOOK_AUXILIARY, "path:canonical+markdown/document"
    return FileClass.UNKNOWN, "no matching rule"
