"""Source policy for the ai-agent-book repository.

Defaults (verified against the official repository on 2026-08-02):
* repository: https://github.com/bojieli/ai-agent-book (Apache-2.0);
* canonical text: book/ (zh-CN);
* translations: top-level book-<lang>/ directories (book-en/, book-es/, ...);
* experiments: chapter<N>/ directories with per-experiment subprojects
  (count is dynamic, never hardcoded);
* status file: docs/EXPERIMENT_STATUS.md (fallback: EXPERIMENT_STATUS.md);
* external repos: registered only, never auto-cloned; pinned SHAs from the
  README appendix and status file are recorded when present.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from pathlib import Path

from aes_book.model import (
    ExternalReference,
    ExternalReferenceStatus,
    ExternalReferenceType,
    FileManifestEntry,
    SourceDefinition,
    SourceKind,
    SourceStatus,
    StatusFileEntry,
)

DEFAULT_AI_AGENT_BOOK_REPOSITORY_URL = "https://github.com/bojieli/ai-agent-book"

EXPERIMENT_ROOT_RE = re.compile(r"^chapter\d+$")
EXPERIMENT_ID_RE = re.compile(r"^\d+-\d+$")
URL_RE = re.compile(r"https?://[A-Za-z0-9_.\-]+(?:\.[A-Za-z0-9_.\-]+)+(?:/[A-Za-z0-9_./~?=&#%+\-]*)?")
GIT_CLONE_SHA_RE = re.compile(
    r"git clone\s+(https?://\S+|git@\S+)\s+(\S+)\s*&&\s*git\s+-C\s+\S+\s+checkout\s+--detach\s+([0-9a-f]{40})"
)


@dataclass(frozen=True)
class BookSourcePolicy:
    canonical_path: str = "book/"
    canonical_language: str = "zh-CN"
    translation_prefixes: tuple[str, ...] = (
        "book-en/",
        "book-es/",
        "book-id/",
        "book-ar/",
        "book-zhtw/",
        "book-ru/",
        "book-ta/",
        "book-vi/",
        "book-ja/",
        "book-tr/",
        "book-ko/",
        "book-hu/",
    )
    status_file_candidates: tuple[str, ...] = (
        "docs/EXPERIMENT_STATUS.md",
        "EXPERIMENT_STATUS.md",
    )
    external_ref_documents: tuple[str, ...] = ("README.md", "docs/EXPERIMENT_STATUS.md")
    external_ref_ignore: tuple[str, ...] = (DEFAULT_AI_AGENT_BOOK_REPOSITORY_URL,)


def default_ai_agent_book_definition(
    *,
    pinned_branch: str = "main",
    pinned_commit: str | None = None,
    repository_url: str = DEFAULT_AI_AGENT_BOOK_REPOSITORY_URL,
) -> SourceDefinition:
    return SourceDefinition(
        source_id="ai-agent-book",
        kind=SourceKind.GIT,
        name="ai-agent-book (深入理解 AI Agent)",
        repository_url=repository_url,
        default_branch="main",
        pinned_branch=pinned_branch,
        pinned_commit=pinned_commit,
        canonical_language="zh-CN",
        canonical_path="book/",
        status=SourceStatus.CONFIGURED,
    )


def classify_file(rel_path: str, policy: BookSourcePolicy) -> tuple[bool, bool]:
    """Return (is_canonical, is_translation)."""
    normalized = rel_path.replace("\\", "/")
    canonical = normalized.startswith(policy.canonical_path)
    translation = any(
        normalized.startswith(prefix)
        for prefix in policy.translation_prefixes
    )
    if not translation and normalized.startswith("book-"):
        translation = True
    return canonical and not translation, translation


def discover_experiment_roots(
    files: list[FileManifestEntry],
    policy: BookSourcePolicy,
) -> list[str]:
    roots: set[str] = set()
    for entry in files:
        parts = entry.rel_path.split("/")
        if parts and EXPERIMENT_ROOT_RE.match(parts[0]):
            roots.add(parts[0])
    return sorted(roots)


def count_experiments(
    files: list[FileManifestEntry],
    policy: BookSourcePolicy,
) -> int:
    """Dynamically count experiment projects (never hardcoded)."""
    roots = discover_experiment_roots(files, policy)
    projects: set[str] = set()
    for entry in files:
        parts = entry.rel_path.split("/")
        if len(parts) >= 2 and parts[0] in roots:
            projects.add(f"{parts[0]}/{parts[1]}")
    return len(projects)


def discover_status_file(
    files: list[FileManifestEntry],
    policy: BookSourcePolicy = BookSourcePolicy(),
) -> tuple[str, str] | None:
    """Return (rel_path, sha256) of the first configured status file present."""
    candidates = {
        entry.rel_path.replace("\\", "/"): entry.sha256
        for entry in files
    }
    for candidate in policy.status_file_candidates:
        if candidate in candidates:
            return candidate, candidates[candidate]
    return None


def parse_status_file_content(text: str) -> list[StatusFileEntry]:
    """Parse status table rows into raw registration entries with distinct fields.

    The four dimensions (directory exists / deps installable / runnable / passed)
    are never merged; None means the row carries no signal for that dimension.
    Column roles are mapped from the markdown header row so a negative value in
    one column does not contaminate the other dimensions.
    """
    rows: list[StatusFileEntry] = []
    seen_separator = False
    header: list[str] = []

    DIMENSION_KEYWORDS: dict[str, tuple[tuple[str, ...], tuple[str, ...]]] = {
        "directory_exists": (
            ("存在", "已提供", "exists", "present"),
            ("缺失", "缺少", "不存在", "missing", "absent"),
        ),
        "deps_installable": (
            ("可安装", "installable", "install ok"),
            ("不可安装", "安装失败", "未通过", "失败", "failed", "not installable", "install failed"),
        ),
        "runnable": (
            ("可运行", "可复现", "runnable", "可跑", "can run"),
            (
                "不可运行",
                "无法运行",
                "运行失败",
                "未通过",
                "失败",
                "failed",
                "not runnable",
                "cannot run",
            ),
        ),
        "passed": (
            ("通过", "passed", "pass", "done", "完成"),
            ("未通过", "失败", "failed", "not passed"),
        ),
    }
    HEADER_COLUMN_HINTS: dict[str, tuple[str, ...]] = {
        "directory_exists": ("目录", "源码", "代码", "存在", "exists", "source"),
        "deps_installable": ("依赖", "安装", "install", "deps"),
        "runnable": ("运行", "复现", "runnable", "run"),
        "passed": ("通过", "pass", "完成", "done", "状态"),
    }

    def _dimension_for_cell(cell: str, dimension: str) -> bool | None:
        text = cell.lower()
        positive, negative = DIMENSION_KEYWORDS[dimension]
        if any(keyword in text for keyword in negative):
            return False
        if any(keyword in text for keyword in positive):
            return True
        return None

    def _is_separator(cells: list[str]) -> bool:
        return any(cell.strip("-").strip() == "" and "-" in cell for cell in cells)

    for line_no, line in enumerate(text.splitlines(), start=1):
        stripped = line.strip()
        if not stripped.startswith("|"):
            continue
        cells = [cell.strip() for cell in stripped.strip("|").split("|")]
        if not seen_separator:
            if _is_separator(cells):
                seen_separator = True
            else:
                header = cells
            continue  # header and separator rows are not data rows
        experiment_id: str | None = None
        for cell in cells:
            if EXPERIMENT_ID_RE.match(cell):
                experiment_id = cell
                break

        def _column_index(dimension: str) -> int | None:
            for index, cell in enumerate(header):
                lowered = cell.lower()
                if any(hint in lowered for hint in HEADER_COLUMN_HINTS[dimension]):
                    return index
            return None

        joined = " ".join(cells).lower()

        def _dimension(dimension: str) -> bool | None:
            column = _column_index(dimension)
            if column is not None and column < len(cells):
                return _dimension_for_cell(cells[column], dimension)
            # Fallback: scan the joined row with dimension-specific keywords.
            positive, negative = DIMENSION_KEYWORDS[dimension]
            if any(keyword in joined for keyword in negative):
                return False
            if any(keyword in joined for keyword in positive):
                return True
            return None

        rows.append(
            StatusFileEntry(
                line_no=line_no,
                raw=stripped,
                cells=cells,
                experiment_id=experiment_id,
                directory_exists=_dimension("directory_exists"),
                deps_installable=_dimension("deps_installable"),
                runnable=_dimension("runnable"),
                passed=_dimension("passed"),
            )
        )
    return rows


def discover_external_references(
    file_content: dict[str, str],
    policy: BookSourcePolicy,
) -> list[ExternalReference]:
    """Register external repository references without cloning them.

    Pinned SHAs from README `git clone ... checkout --detach <sha>` lines are
    recorded; license stays REVIEW_REQUIRED until the external repo is audited.
    """
    references: dict[str, ExternalReference] = {}
    for doc in policy.external_ref_documents:
        text = file_content.get(doc)
        if text is None:
            continue
        for url, _dest, sha in GIT_CLONE_SHA_RE.findall(text):
            url = url.rstrip(".,")
            if _is_ignored_url(url, policy):
                continue
            references[url] = ExternalReference(
                repository_url=url,
                referenced_by=doc,
                reference_type=ExternalReferenceType.EXPERIMENT,
                commit_sha=sha,
                branch=None,
                license_id=None,
                status=ExternalReferenceStatus.REGISTERED,
                license_review_required=True,
            )
        for url in URL_RE.findall(text):
            url = url.rstrip(".,;:)")
            if _is_ignored_url(url, policy) or url in references:
                continue
            references[url] = ExternalReference(
                repository_url=url,
                referenced_by=doc,
                reference_type=ExternalReferenceType.UNKNOWN,
                commit_sha=None,
                branch=None,
                license_id=None,
                status=ExternalReferenceStatus.REGISTERED,
                license_review_required=True,
            )
    return sorted(references.values(), key=lambda ref: ref.repository_url)


def _is_ignored_url(url: str, policy: BookSourcePolicy) -> bool:
    normalized = url.rstrip("/").removesuffix(".git")
    ignored = {
        candidate.rstrip("/").removesuffix(".git")
        for candidate in policy.external_ref_ignore
    }
    return normalized in ignored


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()
