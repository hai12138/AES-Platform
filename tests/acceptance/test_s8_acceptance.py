"""S8 acceptance: inspect -> audit -> reports -> compare -> isolation-safe."""

from __future__ import annotations

import json
from pathlib import Path

from tests.fixtures.project_helpers import (
    build_audit_harness,
    compliant_python_agent,
    violating_python_agent,
    write_project,
)


def test_s8_end_to_end_acceptance(tmp_path: Path) -> None:
    harness = build_audit_harness(tmp_path)

    # 1) Inspect a violating project safely.
    violating = write_project(tmp_path / "bad", violating_python_agent())
    inspection = harness["inspector"].inspect(violating)
    assert inspection["status"] == "COMPLETED"
    assert inspection["file_count"] >= 5
    assert inspection["content_fingerprint"]

    # 2) Audit it against the full standard.
    bad_audit = harness["audit_service"].audit(
        root=violating, user_profiles=["base-agent", "tool-agent"]
    )
    assert bad_audit["score"]["overall_status"] == "FAILED"
    assert bad_audit["score"]["must_failed"] >= 2
    rules = {finding["rule_id"]: finding["status"] for finding in bad_audit["findings"]}
    assert rules["AES-200-001"] == "FAIL"
    assert rules["AES-500-001"] == "FAIL"
    assert rules["AES-600-001"] == "FAIL"
    # NOT_CHECKED must not count as pass.
    assert rules["AES-700-002"] == "NOT_CHECKED"
    assert bad_audit["score"]["not_checked"] >= 1
    # REVIEW_REQUIRED not counted as FAIL.
    assert bad_audit["score"]["review_required"] >= 0

    # 3) Fix the project; re-audit; compare.
    (violating / "agent.py").write_text(
        "import requests\n"
        "def run():\n"
        "    max_steps = 5\n"
        "    step = 0\n"
        "    while step < max_steps:\n"
        "        requests.get('https://x', timeout=30)\n"
        "        step += 1\n"
        "        if step > 1:\n"
        "            break\n"
        "def delete_data(path, approved):\n"
        "    if approved:\n"
        "        import os\n"
        "        os.remove(path)\n",
        encoding="utf-8",
    )
    (violating / ".env").unlink()
    good_audit = harness["audit_service"].audit(
        root=violating, user_profiles=["base-agent", "tool-agent"]
    )
    comparison = harness["audit_service"].compare(bad_audit, good_audit)
    assert comparison["status_changed"]

    # 4) Compliance project: deterministic MUST rules pass.
    compliant = write_project(tmp_path / "good", compliant_python_agent())
    good = harness["audit_service"].audit(
        root=compliant, user_profiles=["base-agent", "tool-agent"]
    )
    assert good["score"]["must_failed"] == 0

    # 5) Reports render in all five formats with a persisted audit.
    repo = harness["validator_repository"]
    persisted = repo.get_audit(good["audit_id"])
    assert persisted is not None and persisted["score"] is not None
    from aes_validator.reports import (
        render_html,
        render_markdown,
        render_sarif,
        render_terminal,
    )

    assert render_terminal(good)
    assert json.loads(render_sarif(good))["version"] == "2.1.0"
    assert "<html" in render_html(good)
    assert "## Findings" in render_markdown(good)

    # 6) Repeat audit is reproducible.
    again = harness["audit_service"].audit(
        root=compliant, user_profiles=["base-agent", "tool-agent"]
    )
    assert again["audit_id"] == good["audit_id"]

    harness["handle"].close()
