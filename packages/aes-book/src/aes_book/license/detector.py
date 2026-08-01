"""Deterministic license detection from a snapshot tree.

Rules:
* a known SPDX identifier is accepted only when its canonical text signature is
  found in a license file (or an explicit declared id is verified against it);
* anything unrecognized, missing or ambiguous returns REVIEW_REQUIRED — the
  detector never guesses;
* unconfirmed licenses must not be packaged.
"""

from __future__ import annotations

import re
from datetime import datetime, timezone
from pathlib import Path

from aes_book.errors import LicenseReviewRequiredError
from aes_book.model import (
    FileManifestEntry,
    LicenseDetectionMethod,
    LicenseManifest,
    LicenseReviewStatus,
)

LICENSE_FILE_NAMES = frozenset(
    {
        "LICENSE",
        "LICENSE.MD",
        "LICENSE.TXT",
        "LICENSE.RST",
        "COPYING",
        "COPYING.MD",
        "COPYING.TXT",
        "NOTICE",
        "NOTICE.MD",
    }
)

MAX_LICENSE_BYTES = 256 * 1024
_WS_RE = re.compile(r"\s+")


def _normalize(text: str) -> str:
    return _WS_RE.sub(" ", text.lower())


def _match_apache(norm: str) -> bool:
    return "apache license" in norm and "version 2.0, january 2004" in norm


def _match_mit(norm: str) -> bool:
    return "permission is hereby granted, free of charge" in norm


def _match_bsd3(norm: str) -> bool:
    return (
        "redistribution and use in source and binary forms" in norm
        and "neither the name of" in norm
    )


def _match_bsd2(norm: str) -> bool:
    return (
        "redistribution and use in source and binary forms" in norm
        and "this list of conditions and the following disclaimer" in norm
        and "neither the name of" not in norm
    )


def _match_gpl3(norm: str) -> bool:
    return (
        "gnu general public license" in norm
        and "affero" not in norm
        and ("version 3, 29 june 2007" in norm or "either version 3 of the license" in norm)
    )


def _match_gpl2(norm: str) -> bool:
    return (
        "gnu general public license" in norm
        and "affero" not in norm
        and ("version 2, june 1991" in norm or "either version 2 of the license" in norm)
    )


def _match_agpl3(norm: str) -> bool:
    return "gnu affero general public license" in norm and "version 3" in norm


def _match_lgpl3(norm: str) -> bool:
    return "gnu lesser general public license" in norm and "version 3" in norm


def _match_mpl2(norm: str) -> bool:
    return "mozilla public license" in norm and "version 2.0" in norm


def _match_isc(norm: str) -> bool:
    return "permission to use, copy, modify, and/or distribute this software" in norm


def _match_unlicense(norm: str) -> bool:
    return (
        "this is free and unencumbered software released into the public domain" in norm
    )


def _match_cc0(norm: str) -> bool:
    return "cc0 1.0 universal" in norm


def _match_ccby4(norm: str) -> bool:
    return "creative commons attribution 4.0" in norm


def _match_ccbysa4(norm: str) -> bool:
    return "creative commons attribution-sharealike 4.0" in norm


KNOWN_LICENSE_MATCHERS: dict[str, tuple[tuple[str, ...], object]] = {
    "Apache-2.0": (("apache-2.0",), _match_apache),
    "MIT": (("mit",), _match_mit),
    "BSD-3-Clause": (("bsd-3-clause", "bsd 3-clause"), _match_bsd3),
    "BSD-2-Clause": (("bsd-2-clause", "bsd 2-clause"), _match_bsd2),
    "GPL-3.0-only": (("gpl-3.0-only", "gpl-3.0"), _match_gpl3),
    "GPL-2.0-only": (("gpl-2.0-only", "gpl-2.0"), _match_gpl2),
    "AGPL-3.0-only": (("agpl-3.0-only", "agpl-3.0"), _match_agpl3),
    "LGPL-3.0-only": (("lgpl-3.0-only", "lgpl-3.0"), _match_lgpl3),
    "MPL-2.0": (("mpl-2.0",), _match_mpl2),
    "ISC": (("isc",), _match_isc),
    "Unlicense": (("unlicense",), _match_unlicense),
    "CC0-1.0": (("cc0-1.0",), _match_cc0),
    "CC-BY-4.0": (("cc-by-4.0",), _match_ccby4),
    "CC-BY-SA-4.0": (("cc-by-sa-4.0",), _match_ccbysa4),
}


def _known_by_declared(declared: str) -> str | None:
    lowered = declared.strip().lower()
    for license_id, (aliases, _matcher) in KNOWN_LICENSE_MATCHERS.items():
        if license_id.lower() == lowered or lowered in aliases:
            return license_id
    return None


def _review_required(
    method: LicenseDetectionMethod,
    *,
    license_file_path: str | None = None,
    detected_at: datetime,
) -> LicenseManifest:
    return LicenseManifest(
        license_id=None,
        license_file_path=license_file_path,
        detection_method=method,
        confidence=0.0,
        allow_local_clone=False,
        allow_redistribution=False,
        allow_packaging=False,
        requires_review=True,
        review_status=LicenseReviewStatus.PENDING,
        detected_at=detected_at,
    )


def _known(license_id: str, method: LicenseDetectionMethod, license_file_path: str, detected_at: datetime) -> LicenseManifest:
    return LicenseManifest(
        license_id=license_id,
        license_file_path=license_file_path,
        detection_method=method,
        confidence=1.0,
        allow_local_clone=True,
        allow_redistribution=True,
        allow_packaging=True,
        requires_review=False,
        review_status=LicenseReviewStatus.NOT_REQUIRED,
        detected_at=detected_at,
    )


def detect_source_license(
    files: list[FileManifestEntry],
    snapshot_root: Path,
    *,
    declared: str | None = None,
) -> LicenseManifest:
    """Detect the source license from the snapshot tree.

    Returns a LicenseManifest; requires_review=True means the license could not
    be confirmed and the content must not be packaged.
    """
    detected_at = datetime.now(timezone.utc)
    candidates = [
        entry
        for entry in files
        if Path(entry.rel_path).name.upper() in LICENSE_FILE_NAMES
    ]
    candidates.sort(key=lambda entry: (entry.rel_path.count("/"), entry.rel_path))
    if not candidates:
        return _review_required(
            LicenseDetectionMethod.NONE_FOUND,
            detected_at=detected_at,
        )

    entry = candidates[0]
    try:
        content = (snapshot_root / entry.rel_path).read_bytes()[:MAX_LICENSE_BYTES]
    except OSError:
        return _review_required(
            LicenseDetectionMethod.UNRECOGNIZED_FILE,
            license_file_path=entry.rel_path,
            detected_at=detected_at,
        )
    norm = _normalize(content.decode("utf-8", errors="replace"))

    matched: list[str] = [
        license_id
        for license_id, (_aliases, matcher) in KNOWN_LICENSE_MATCHERS.items()
        if matcher(norm)  # type: ignore[operator]
    ]

    if declared:
        known = _known_by_declared(declared)
        if known is not None and known in matched:
            return _known(
                known,
                LicenseDetectionMethod.DECLARED,
                entry.rel_path,
                detected_at,
            )
        return _review_required(
            LicenseDetectionMethod.UNRECOGNIZED_FILE,
            license_file_path=entry.rel_path,
            detected_at=detected_at,
        )

    if len(matched) == 1:
        return _known(matched[0], LicenseDetectionMethod.FILE_SCAN, entry.rel_path, detected_at)
    return _review_required(
        LicenseDetectionMethod.UNRECOGNIZED_FILE,
        license_file_path=entry.rel_path,
        detected_at=detected_at,
    )


def ensure_packaging_allowed(manifest: LicenseManifest, context: str) -> None:
    """Raise LicenseReviewRequiredError when a license is unconfirmed."""
    if manifest.requires_review:
        raise LicenseReviewRequiredError(
            f"license for {context} is unconfirmed (REVIEW_REQUIRED); packaging is blocked",
            details={
                "context": context,
                "license_id": manifest.license_id,
                "detection_method": manifest.detection_method.value,
                "license_file_path": manifest.license_file_path,
            },
        )
