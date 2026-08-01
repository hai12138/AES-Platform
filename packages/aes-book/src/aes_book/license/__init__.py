"""License discovery and packaging policy."""

from aes_book.license.detector import (
    LICENSE_FILE_NAMES,
    detect_source_license,
    ensure_packaging_allowed,
)

__all__ = ["LICENSE_FILE_NAMES", "detect_source_license", "ensure_packaging_allowed"]
