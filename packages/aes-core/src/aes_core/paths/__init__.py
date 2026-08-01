"""Path normalization and traversal protection."""

from aes_core.paths.safety import (
    _strip_extended_prefix,
    is_safe_relative,
    is_within_root,
    normalize_path,
    resolve_within_root,
    safe_join,
)

__all__ = [
    "normalize_path",
    "resolve_within_root",
    "safe_join",
    "is_within_root",
    "is_safe_relative",
    "_strip_extended_prefix",
]
