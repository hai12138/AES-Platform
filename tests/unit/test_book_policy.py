"""ai-agent-book source policy: canonical paths, dynamic experiments, status rows."""

from __future__ import annotations

from pathlib import Path

from aes_book.model import (
    ExternalReference,
    ExternalReferenceStatus,
    FileManifestEntry,
    FileType,
)
from aes_book.policy.ai_agent_book import (
    BookSourcePolicy,
    classify_file,
    count_experiments,
    default_ai_agent_book_definition,
    discover_experiment_roots,
    discover_external_references,
    discover_status_file,
    parse_status_file_content,
)


def _entry(rel: str) -> FileManifestEntry:
    return FileManifestEntry(
        rel_path=rel,
        size=1,
        sha256="0" * 64,
        file_type=FileType.OTHER,
        is_canonical=False,
        is_translation=False,
    )


def test_default_definition_is_git_book_source() -> None:
    definition = default_ai_agent_book_definition()
    assert definition.source_id == "ai-agent-book"
    assert definition.canonical_language == "zh-CN"
    assert definition.canonical_path == "book/"
    assert definition.default_branch == "main"


def test_classify_canonical_and_translation() -> None:
    policy = BookSourcePolicy()
    assert classify_file("book/chapter1.md", policy) == (True, False)
    assert classify_file("book/images/fig.svg", policy) == (True, False)
    assert classify_file("book-en/chapter1.md", policy) == (False, True)
    assert classify_file("book-ja/chapter1.md", policy) == (False, True)
    assert classify_file("chapter1/context/main.py", policy) == (False, False)
    assert classify_file("README.md", policy) == (False, False)


def test_experiment_count_is_dynamic_never_hardcoded() -> None:
    policy = BookSourcePolicy()
    files = [
        _entry("chapter1/context/README.md"),
        _entry("chapter1/context/main.py"),
        _entry("chapter1/web-search/README.md"),
        _entry("chapter2/learning/README.md"),
        _entry("book/chapter1.md"),
        _entry("docs/EXPERIMENT_STATUS.md"),
    ]
    assert discover_experiment_roots(files, policy) == ["chapter1", "chapter2"]
    assert count_experiments(files, policy) == 3
    # Adding a project changes the count dynamically.
    files.append(_entry("chapter3/new/README.md"))
    assert count_experiments(files, policy) == 4


def test_status_file_discovery() -> None:
    files = [
        _entry("docs/EXPERIMENT_STATUS.md"),
        _entry("book/chapter1.md"),
    ]
    found = discover_status_file(files)
    assert found is not None
    assert found[0] == "docs/EXPERIMENT_STATUS.md"
    assert len(found[1]) == 64


def test_status_file_rows_keep_dimensions_separate() -> None:
    text = (
        "| 实验 | 目录存在 | 依赖可安装 | 可运行 | 通过 |\n"
        "| --- | --- | --- | --- | --- |\n"
        "| 1-1 | 存在 | 可安装 | 可运行 | 通过 |\n"
        "| 2-1 | 存在 | 未通过 | - | - |\n"
    )
    rows = parse_status_file_content(text)
    assert len(rows) == 2
    first, second = rows
    assert first.experiment_id == "1-1"
    assert first.directory_exists is True
    assert first.deps_installable is True
    assert first.runnable is True
    assert first.passed is True
    assert second.experiment_id == "2-1"
    assert second.directory_exists is True
    assert second.deps_installable is False
    assert second.runnable is None
    assert second.passed is None


def test_status_file_rows_without_experiment_id_are_registered() -> None:
    rows = parse_status_file_content("| --- | --- |\n| 没有实验编号 | 未知 |\n")
    assert len(rows) == 1
    assert rows[0].experiment_id is None
    assert rows[0].directory_exists is None


def test_external_references_registered_with_pinned_sha() -> None:
    content = {
        "README.md": (
            "# book\n"
            "git clone https://github.com/example/ext-repo.git chapter6/ext-repo "
            "&& git -C chapter6/ext-repo checkout --detach "
            "0123456789abcdef0123456789abcdef01234567\n"
        ),
        "docs/EXPERIMENT_STATUS.md": "| 1-1 | https://github.com/other/repo |\n",
    }
    refs = discover_external_references(content, BookSourcePolicy())
    urls = {ref.repository_url for ref in refs}
    assert "https://github.com/example/ext-repo.git" in urls
    assert "https://github.com/other/repo" in urls
    clone_ref = next(ref for ref in refs if ref.repository_url.endswith("ext-repo.git"))
    assert clone_ref.commit_sha == "0123456789abcdef0123456789abcdef01234567"
    assert clone_ref.status is ExternalReferenceStatus.REGISTERED
    assert clone_ref.license_review_required is True
    assert clone_ref.license_id is None


def test_external_references_exclude_the_source_repository() -> None:
    policy = BookSourcePolicy()
    content = {
        "README.md": (
            "git clone https://github.com/bojieli/ai-agent-book.git book\n"
            "git clone https://github.com/example/other.git other\n"
        )
    }
    refs = discover_external_references(content, policy)
    urls = [ref.repository_url for ref in refs]
    assert "https://github.com/example/other.git" in urls
    assert "https://github.com/bojieli/ai-agent-book.git" not in urls


def test_default_policy_points_to_official_repository() -> None:
    definition = default_ai_agent_book_definition()
    assert "bojieli/ai-agent-book" in definition.repository_url
