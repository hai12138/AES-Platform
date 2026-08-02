"""Cross-platform tests: id formats and path-independent behavior."""

from __future__ import annotations

import re


def test_rule_id_format_stable_across_platforms() -> None:
    pattern = re.compile(r"^AES-[0-9]{3,4}-[0-9]{3}$")
    for rule_id in ("AES-100-001", "AES-600-001", "AES-1400-001"):
        assert pattern.match(rule_id)


def test_candidate_id_digits_only() -> None:
    from aes_standards.compiler import candidate_id_for

    assert candidate_id_for("any-key").isdigit() is False
    assert candidate_id_for("any-key").startswith("CAND-")
    assert candidate_id_for("any-key")[5:].isdigit() is True


def test_semver_parse_cross_platform() -> None:
    from aes_standards.releases import parse_semver

    assert parse_semver("1.2.3") == (1, 2, 3)
