"""S3 public contract tests: ADR-0002 schema, ID patterns, status enums."""

from __future__ import annotations

import re
from datetime import datetime
from pathlib import Path

import yaml
from jsonschema import Draft202012Validator

from aes_book.compiler.model import BlockType, CompileStatus, FileClass
from aes_book.compiler.parser import PARSER_VERSION
from aes_book.compiler import COMPILER_VERSION
from aes_core.errors import ErrorCode


def test_compiler_and_parser_versions_are_stable() -> None:
    assert COMPILER_VERSION == "0.1.0"
    assert "markdown-it-py" in PARSER_VERSION


def test_block_type_enum_contains_frozen_and_extended_values() -> None:
    values = {block.value for block in BlockType}
    for frozen in (
        "HEADING", "PARAGRAPH", "LIST", "TABLE", "CODE_BLOCK", "QUOTE", "LINK",
        "IMAGE_REFERENCE", "SVG", "FORMULA", "FOOTNOTE", "EXPERIMENT_DESCRIPTION",
        "EXTERNAL_REPOSITORY_MAP", "OTHER",
    ):
        assert frozen in values
    for extended in (
        "DOCUMENT", "FRONT_MATTER", "SECTION", "LIST_ITEM", "TABLE_ROW",
        "HTML_BLOCK", "EXPERIMENT_DECLARATION", "EXPERIMENT_STEP", "METRIC_DECLARATION",
        "LICENSE_REFERENCE", "UNKNOWN_BLOCK", "LINK_REFERENCE",
        "EXTERNAL_REPOSITORY_REFERENCE",
    ):
        assert extended in values


def test_compile_status_values_stable() -> None:
    assert [status.value for status in CompileStatus] == [
        "PENDING", "COMPILING", "COMPILED", "PARTIAL", "REVIEW_REQUIRED", "FAILED", "SUPERSEDED",
    ]


def test_file_class_values_stable() -> None:
    assert [file_class.value for file_class in FileClass] == [
        "BOOK_CHAPTER", "BOOK_AUXILIARY", "EXPERIMENT_STATUS", "EXPERIMENT_README",
        "CODE", "CONFIGURATION", "IMAGE", "DIAGRAM", "LICENSE", "NOTICE",
        "TRANSLATION", "GENERATED", "UNKNOWN",
    ]


def test_adr_0002_schema_extension_is_valid(repo_root: Path) -> None:
    schema = yaml.safe_load(
        (repo_root / "schemas" / "source-block.schema.yaml").read_text(encoding="utf-8")
    )
    Draft202012Validator.check_schema(schema)
    block_types = set(schema["properties"]["block_type"]["enum"])
    for extended in ("DOCUMENT", "FRONT_MATTER", "UNKNOWN_BLOCK", "LINK_REFERENCE"):
        assert extended in block_types
    assert "logical_block_id" in schema["properties"]
    assert re.match(r"\^AABL", schema["properties"]["logical_block_id"]["pattern"])
    assert "start_line" in schema["properties"]


def test_compile_error_codes_stable() -> None:
    assert ErrorCode.COMPILE_FAILED.value == "compile.failed"
    assert ErrorCode.COMPILE_LIMIT.value == "compile.limit"
    assert ErrorCode.COMPILE_NOT_FOUND.value == "compile.not_found"


def test_adr_document_exists(repo_root: Path) -> None:
    adr = (repo_root / "docs" / "adr" / "ADR-0002-source-block-contract-extension.md").read_text(
        encoding="utf-8"
    )
    assert "logical_block_id" in adr
    assert "向后兼容" in adr


def test_snapshot_block_id_pattern_contract() -> None:
    pattern = re.compile(r"^AAB:[a-f0-9]{40}:.+:.+:[0-9]+$")
    sample = "AAB:0123456789abcdef0123456789abcdef01234567:book/ch-01.md:abc123:12"
    assert pattern.match(sample)
