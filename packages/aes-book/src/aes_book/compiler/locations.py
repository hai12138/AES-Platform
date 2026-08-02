"""Source location computation for blocks."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class SourceLocation:
    start_line: int
    end_line: int
    start_col: int
    end_col: int

    def as_string(self, file_path: str) -> str:
        """Frozen source_location format: file:start-end (1-based lines)."""
        return f"{file_path}:{self.start_line}-{self.end_line}"


def _col_of_first_non_space(line: str) -> int:
    for index, char in enumerate(line):
        if char not in (" ", "\t"):
            return index + 1
    return len(line) + 1


def _col_of_last_non_space(line: str) -> int:
    stripped = line.rstrip(" \t\r\n")
    return len(stripped) if stripped else 0


def location_for_line_range(
    lines: list[str],
    start_line: int,
    end_line: int,
) -> SourceLocation:
    """1-based line range -> precise-ish columns.

    start_col = first non-whitespace column of the start line;
    end_col = last non-whitespace column of the end line.
    """
    start_line = max(1, start_line)
    end_line = min(max(start_line, end_line), len(lines))
    start_text = lines[start_line - 1] if start_line - 1 < len(lines) else ""
    end_text = lines[end_line - 1] if end_line - 1 < len(lines) else start_text
    return SourceLocation(
        start_line=start_line,
        end_line=end_line,
        start_col=_col_of_first_non_space(start_text),
        end_col=_col_of_last_non_space(end_text),
    )
