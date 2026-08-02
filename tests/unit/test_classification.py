"""Source File classification traceability."""

from __future__ import annotations

from aes_book.compiler.classification import classify_file
from aes_book.compiler.model import FileClass
from aes_book.model import FileManifestEntry, FileType
from aes_book.policy.ai_agent_book import BookSourcePolicy


def _entry(rel: str, file_type: FileType = FileType.OTHER, translation: bool = False) -> FileManifestEntry:
    return FileManifestEntry(
        rel_path=rel,
        size=1,
        sha256="0" * 64,
        file_type=file_type,
        is_canonical=rel.startswith("book/"),
        is_translation=translation,
    )


def test_book_chapter_classification() -> None:
    file_class, reason = classify_file("book/chapter1.md", _entry("book/chapter1.md"), BookSourcePolicy())
    assert file_class is FileClass.BOOK_CHAPTER
    assert "chapter" in reason


def test_book_auxiliary() -> None:
    file_class, _reason = classify_file("book/preamble.tex", _entry("book/preamble.tex"), BookSourcePolicy())
    assert file_class is FileClass.BOOK_AUXILIARY


def test_translation_overrides_chapter() -> None:
    entry = _entry("book-en/chapter1.md", translation=True)
    file_class, reason = classify_file("book-en/chapter1.md", entry, BookSourcePolicy())
    assert file_class is FileClass.TRANSLATION
    assert "translation" in reason


def test_experiment_status() -> None:
    file_class, _reason = classify_file(
        "docs/EXPERIMENT_STATUS.md", _entry("docs/EXPERIMENT_STATUS.md"), BookSourcePolicy()
    )
    assert file_class is FileClass.EXPERIMENT_STATUS


def test_experiment_readme() -> None:
    file_class, _reason = classify_file(
        "chapter1/context/README.md", _entry("chapter1/context/README.md"), BookSourcePolicy()
    )
    assert file_class is FileClass.EXPERIMENT_README


def test_code_configuration_image_diagram() -> None:
    assert classify_file("src/main.py", _entry("src/main.py"), BookSourcePolicy())[0] is FileClass.CODE
    assert classify_file("pyproject.toml", _entry("pyproject.toml"), BookSourcePolicy())[0] is FileClass.CONFIGURATION
    assert classify_file("pic.png", _entry("pic.png"), BookSourcePolicy())[0] is FileClass.IMAGE
    assert classify_file("fig.svg", _entry("fig.svg"), BookSourcePolicy())[0] is FileClass.DIAGRAM


def test_license_and_notice() -> None:
    assert classify_file("LICENSE", _entry("LICENSE"), BookSourcePolicy())[0] is FileClass.LICENSE
    assert classify_file("NOTICE", _entry("NOTICE"), BookSourcePolicy())[0] is FileClass.NOTICE


def test_generated_path_marker() -> None:
    file_class, reason = classify_file(
        "chapter7/vendor/thing.py", _entry("chapter7/vendor/thing.py"), BookSourcePolicy()
    )
    assert file_class is FileClass.GENERATED
    assert "vendor" in reason


def test_unknown_classification() -> None:
    assert classify_file("weird.file", _entry("weird.file"), BookSourcePolicy())[0] is FileClass.UNKNOWN


def test_classification_is_traceable_not_extension_only() -> None:
    file_class, reason = classify_file("book/chapter1.md", _entry("book/chapter1.md"), BookSourcePolicy())
    assert reason  # human-readable rationale
    assert file_class is not FileClass.UNKNOWN
