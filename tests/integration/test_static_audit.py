"""S8 static audit integration: compliant vs violating fixtures."""

from __future__ import annotations

from pathlib import Path

from aes_validator.model.enums import FindingStatus
from aes_validator.reports import (
    render_html,
    render_json,
    render_markdown,
    render_sarif,
    render_terminal,
)
from tests.fixtures.project_helpers import (
    build_audit_harness,
    compliant_python_agent,
    violating_python_agent,
    write_project,
)


def _by_rule(audit) -> dict[str, str]:
    return {finding["rule_id"]: finding["status"] for finding in audit["findings"]}


def test_compliant_project_passes_must_rules(tmp_path: Path) -> None:
    harness = build_audit_harness(tmp_path)
    project = write_project(tmp_path / "p", compliant_python_agent())
    audit = harness["audit_service"].audit(
        root=project, user_profiles=["base-agent", "tool-agent"]
    )
    score = audit["score"]
    assert score["must_failed"] == 0
    assert score["overall_status"] in {"PASSED", "REVIEW_REQUIRED"}
    rules = _by_rule(audit)
    assert rules["AES-200-001"] == "PASS"
    assert rules["AES-400-001"] == "PASS"
    assert rules["AES-500-001"] == "PASS"
    assert rules["AES-600-001"] == "PASS"
    assert rules["AES-700-001"] == "PASS"
    assert rules["AES-700-002"] == "NOT_CHECKED"  # RUNTIME -> S9
    assert score["coverage"] > 0.5
    harness["handle"].close()


def test_violating_project_fails_deterministic_rules(tmp_path: Path) -> None:
    harness = build_audit_harness(tmp_path)
    project = write_project(tmp_path / "p", violating_python_agent())
    audit = harness["audit_service"].audit(
        root=project, user_profiles=["base-agent", "tool-agent"]
    )
    rules = _by_rule(audit)
    assert rules["AES-200-001"] == "FAIL"  # infinite loop
    assert rules["AES-500-001"] == "FAIL"  # HTTP without timeout
    assert rules["AES-600-001"] == "FAIL"  # write without approval / secret
    assert audit["score"]["overall_status"] == "FAILED"
    failures = [
        finding
        for finding in audit["findings"]
        if finding["status"] == FindingStatus.FAIL.value
    ]
    assert failures
    assert any(finding["start_line"] for finding in failures)
    harness["handle"].close()


def test_findings_have_evidence_and_line_numbers(tmp_path: Path) -> None:
    harness = build_audit_harness(tmp_path)
    project = write_project(tmp_path / "p", violating_python_agent())
    audit = harness["audit_service"].audit(
        root=project, user_profiles=["base-agent", "tool-agent"]
    )
    loop_finding = next(
        f for f in audit["findings"] if f["rule_id"] == "AES-200-001"
    )
    assert loop_finding["file"] == "agent.py"
    assert loop_finding["start_line"] is not None
    assert loop_finding["evidence_hash"]
    harness["handle"].close()


def test_not_checked_and_review_required_not_fail(tmp_path: Path) -> None:
    harness = build_audit_harness(tmp_path)
    project = write_project(tmp_path / "p", {"README.md": "# Only docs\n"})
    audit = harness["audit_service"].audit(root=project, user_profiles=["base-agent"])
    statuses = {finding["status"] for finding in audit["findings"]}
    assert FindingStatus.NOT_CHECKED.value in statuses or FindingStatus.NOT_APPLICABLE.value in statuses
    assert audit["score"]["must_failed"] == 0
    harness["handle"].close()


def test_audit_reproducible_same_audit_id(tmp_path: Path) -> None:
    harness = build_audit_harness(tmp_path)
    project = write_project(tmp_path / "p", compliant_python_agent())
    first = harness["audit_service"].audit(root=project, user_profiles=["base-agent", "tool-agent"])
    second = harness["audit_service"].audit(root=project, user_profiles=["base-agent", "tool-agent"])
    assert first["audit_id"] == second["audit_id"]
    assert first["findings"] == second["findings"]
    harness["handle"].close()


def test_audit_compare_detects_changes(tmp_path: Path) -> None:
    harness = build_audit_harness(tmp_path)
    project = write_project(tmp_path / "p", violating_python_agent())
    first = harness["audit_service"].audit(
        root=project, user_profiles=["base-agent", "tool-agent"]
    )
    # Fix the infinite loop and timeout.
    (project / "agent.py").write_text(
        "import requests\n"
        "def run():\n"
        "    max_steps = 5\n"
        "    step = 0\n"
        "    while step < max_steps:\n"
        "        requests.get('https://x', timeout=10)\n"
        "        step += 1\n"
        "        break\n",
        encoding="utf-8",
    )
    second = harness["audit_service"].audit(
        root=project, user_profiles=["base-agent", "tool-agent"]
    )
    comparison = harness["audit_service"].compare(first, second)
    assert comparison["added_findings"] or comparison["resolved_findings"] or comparison["status_changed"]
    assert "AES-200-001" in comparison["status_changed"]
    assert comparison["standard_changed"] is False
    harness["handle"].close()


def test_audit_compare_marks_standard_change(tmp_path: Path) -> None:
    harness = build_audit_harness(tmp_path)
    project = write_project(tmp_path / "p", compliant_python_agent())
    first = harness["audit_service"].audit(root=project, user_profiles=["base-agent"])
    second = harness["audit_service"].audit(
        root=project, user_profiles=["base-agent", "tool-agent"]
    )
    comparison = harness["audit_service"].compare(first, second)
    assert comparison["profile_changed"] is True
    harness["handle"].close()


def test_all_report_formats_render(tmp_path: Path) -> None:
    harness = build_audit_harness(tmp_path)
    project = write_project(tmp_path / "p", violating_python_agent())
    audit = harness["audit_service"].audit(
        root=project, user_profiles=["base-agent", "tool-agent"]
    )
    terminal = render_terminal(audit)
    assert audit["audit_id"] in terminal
    assert "MUST" in terminal
    parsed = __import__("json").loads(render_json(audit))
    assert parsed["audit_id"] == audit["audit_id"]
    markdown = render_markdown(audit)
    assert "## Findings" in markdown
    html = render_html(audit)
    assert "<html" in html and "AES-200-001" in html
    sarif = __import__("json").loads(render_sarif(audit))
    assert sarif["version"] == "2.1.0"
    rule_ids = {rule["id"] for rule in sarif["runs"][0]["tool"]["driver"]["rules"]}
    assert "AES-200-001" in rule_ids
    harness["handle"].close()


def test_validator_error_does_not_lose_other_rules(tmp_path: Path) -> None:
    harness = build_audit_harness(tmp_path)
    project = write_project(tmp_path / "p", violating_python_agent())

    class BrokenValidator:
        validator_id = "broken"
        version = "0.1"
        supported_rule_ids = ["AES-200-001"]

        def validate(self, context):
            raise RuntimeError("validator crash")

    registry = harness["audit_service"].validator_registry
    registry.register(BrokenValidator())  # type: ignore[arg-type]
    audit = harness["audit_service"].audit(
        root=project, user_profiles=["base-agent", "tool-agent"]
    )
    statuses = _by_rule(audit)
    assert statuses["AES-200-001"] == "ERROR"
    assert statuses["AES-500-001"] == "FAIL"
    assert statuses["AES-600-001"] == "FAIL"
    assert audit["score"]["validator_errors"] >= 1
    harness["handle"].close()


def test_exempted_finding_linked_to_exception(tmp_path: Path) -> None:
    harness = build_audit_harness(tmp_path)
    project = write_project(tmp_path / "p", violating_python_agent())
    from aes_standards.model.enums import ExceptionStatus
    from aes_standards.model.types import ExceptionRecord
    from datetime import datetime, timedelta

    exception = ExceptionRecord(
        exception_id="EXC-1",
        rule_id="AES-500-001",
        rule_version="1.0.0",
        scope="fixture",
        reason="test exception",
        risk_acceptance="accepted for fixture",
        approved_by="fixture",
        status=ExceptionStatus.APPROVED,
        created_at=datetime.now(),
        expires_at=datetime.now() + timedelta(days=30),
        review_at=datetime.now() + timedelta(days=30),
        project_id=None,
    )
    harness["standards_repository"].create_exception(exception)
    audit = harness["audit_service"].audit(
        root=project, user_profiles=["base-agent", "tool-agent"]
    )
    statuses = _by_rule(audit)
    assert statuses["AES-500-001"] == "EXEMPTED"
    finding = next(f for f in audit["findings"] if f["rule_id"] == "AES-500-001")
    assert finding["exception"] == "EXC-1"
    harness["handle"].close()


def test_changed_only_reports_delta_without_skipping_rules(tmp_path: Path) -> None:
    harness = build_audit_harness(tmp_path)
    project = write_project(tmp_path / "p", violating_python_agent())
    # Establish a scan baseline via the inspector.
    harness["inspector"].inspect(project)
    first = harness["audit_service"].audit(
        root=project, user_profiles=["base-agent", "tool-agent"]
    )
    # Change a single file.
    (project / "README.md").write_text("# Updated\n", encoding="utf-8")
    changed = harness["audit_service"].audit(
        root=project, user_profiles=["base-agent", "tool-agent"], changed_only=True
    )
    assert changed["changed_only"] is True
    assert changed["changed_file_count"] >= 1
    assert "README.md" in changed["changed_files"]
    # All applicable rules are still evaluated (no missed dependency rules).
    assert len(changed["findings"]) == len(first["findings"])
    harness["handle"].close()
