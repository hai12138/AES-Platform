"""Source location mapping precision."""

from __future__ import annotations

from aes_book.compiler.locations import SourceLocation, location_for_line_range


def test_location_for_line_range() -> None:
    lines = ["  indented start", "middle", "end  "]
    location = location_for_line_range(lines, 1, 3)
    assert location.start_line == 1
    assert location.end_line == 3
    assert location.start_col == 3  # first non-space col of line 1
    assert location.end_col == 3    # last non-space col of line 3


def test_location_string_format() -> None:
    location = SourceLocation(start_line=41, end_line=42, start_col=1, end_col=24)
    assert location.as_string("book/ch-01.md") == "book/ch-01.md:41-42"


def test_location_clamps_ranges() -> None:
    lines = ["only"]
    location = location_for_line_range(lines, 0, 99)
    assert location.start_line == 1
    assert location.end_line == 1
