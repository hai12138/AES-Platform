"""License detector: known licenses, unknowns and REVIEW_REQUIRED."""

from __future__ import annotations

from pathlib import Path

import pytest

from aes_book.errors import LicenseReviewRequiredError
from aes_book.license.detector import (
    detect_source_license,
    ensure_packaging_allowed,
)
from aes_book.model import FileManifestEntry, FileType, LicenseDetectionMethod
from aes_book.policy.ai_agent_book import file_sha256


def _entry(root: Path, rel: str, content: str) -> FileManifestEntry:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    return FileManifestEntry(
        rel_path=rel,
        size=path.stat().st_size,
        sha256=file_sha256(path),
        file_type=FileType.OTHER,
        is_canonical=False,
        is_translation=False,
    )


APACHE_LICENSE_TEXT = (
    "Apache License\nVersion 2.0, January 2004\n"
    "http://www.apache.org/licenses/\n\n"
    "Licensed under the Apache License, Version 2.0 (the \"License\");\n"
    "you may not use this file except in compliance with the License.\n"
)


def test_apache_license_detected(tmp_path: Path) -> None:
    entries = [_entry(tmp_path, "LICENSE", APACHE_LICENSE_TEXT)]
    manifest = detect_source_license(entries, tmp_path)
    assert manifest.license_id == "Apache-2.0"
    assert manifest.requires_review is False
    assert manifest.allow_packaging is True
    assert manifest.confidence == 1.0
    assert manifest.detection_method is LicenseDetectionMethod.FILE_SCAN


def test_mit_license_detected(tmp_path: Path) -> None:
    text = "MIT License\n\nPermission is hereby granted, free of charge, to any person..."
    manifest = detect_source_license([_entry(tmp_path, "LICENSE.md", text)], tmp_path)
    assert manifest.license_id == "MIT"
    assert manifest.requires_review is False


def test_no_license_file_returns_review_required(tmp_path: Path) -> None:
    entries = [_entry(tmp_path, "book/chapter1.md", "# 1\n")]
    manifest = detect_source_license(entries, tmp_path)
    assert manifest.license_id is None
    assert manifest.requires_review is True
    assert manifest.allow_packaging is False
    assert manifest.detection_method is LicenseDetectionMethod.NONE_FOUND


def test_unrecognized_license_file_returns_review_required(tmp_path: Path) -> None:
    entries = [_entry(tmp_path, "LICENSE", "Custom license text that matches nothing\n")]
    manifest = detect_source_license(entries, tmp_path)
    assert manifest.license_id is None
    assert manifest.requires_review is True
    assert manifest.allow_packaging is False
    assert manifest.detection_method is LicenseDetectionMethod.UNRECOGNIZED_FILE


def test_declared_license_verified_against_file(tmp_path: Path) -> None:
    entries = [_entry(tmp_path, "LICENSE", APACHE_LICENSE_TEXT)]
    manifest = detect_source_license(entries, tmp_path, declared="Apache-2.0")
    assert manifest.license_id == "Apache-2.0"
    assert manifest.requires_review is False
    assert manifest.detection_method is LicenseDetectionMethod.DECLARED


def test_declared_license_without_file_is_review_required(tmp_path: Path) -> None:
    entries = [_entry(tmp_path, "book/chapter1.md", "# 1\n")]
    manifest = detect_source_license(entries, tmp_path, declared="MIT")
    assert manifest.requires_review is True


def test_declared_license_mismatch_is_review_required(tmp_path: Path) -> None:
    entries = [_entry(tmp_path, "LICENSE", "MIT License\nPermission is hereby granted...")]
    manifest = detect_source_license(entries, tmp_path, declared="Apache-2.0")
    assert manifest.requires_review is True


def test_packaging_blocked_for_unconfirmed_license(tmp_path: Path) -> None:
    entries = [_entry(tmp_path, "book/chapter1.md", "# 1\n")]
    manifest = detect_source_license(entries, tmp_path)
    with pytest.raises(LicenseReviewRequiredError):
        ensure_packaging_allowed(manifest, context="ai-agent-book")


def test_packaging_allowed_for_known_license(tmp_path: Path) -> None:
    manifest = detect_source_license(
        [_entry(tmp_path, "LICENSE", APACHE_LICENSE_TEXT)], tmp_path
    )
    ensure_packaging_allowed(manifest, context="ai-agent-book")
