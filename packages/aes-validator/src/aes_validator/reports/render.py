"""Deterministic audit report rendering; never executes project content."""

from __future__ import annotations

import html
import json
import urllib.parse
from typing import Any


def render_terminal(audit: dict[str, Any]) -> str:
    score = audit["score"] or {}
    lines = [
        f"Audit: {audit['audit_id']}",
        f"Project: {audit['project_id']}",
        f"Standard: {audit['standard_release']} ({audit['standard_snapshot']})",
        f"Profiles: {', '.join(audit['profile_ids'])}",
        f"Status: {score.get('overall_status', 'UNKNOWN')}",
        f"MUST: {score.get('must_passed', 0)}/{score.get('must_total', 0)} passed, "
        f"{score.get('must_failed', 0)} failed",
        f"SHOULD: {score.get('should_passed', 0)}/{score.get('should_total', 0)} passed, "
        f"{score.get('should_failed', 0)} failed",
        f"Coverage: {score.get('coverage', 0):.1%}",
        f"Review Required: {score.get('review_required', 0)}",
        f"Not Checked: {score.get('not_checked', 0)}",
        f"Validator Errors: {score.get('validator_errors', 0)}",
        "",
        "MUST failures:",
    ]
    failures = [
        finding
        for finding in audit["findings"]
        if finding["status"] == "FAIL"
    ]
    for finding in failures[:10]:
        location = finding["file"] or "(no file)"
        if finding["start_line"]:
            location += f":{finding['start_line']}"
        lines.append(f"  [{finding['severity']}] {finding['rule_id']} {location} {finding['message']}")
    if not failures:
        lines.append("  none")
    lines.append("")
    lines.append("REVIEW_REQUIRED:")
    reviews = [
        finding for finding in audit["findings"]
        if finding["status"] == "REVIEW_REQUIRED"
    ]
    for finding in reviews[:10]:
        lines.append(f"  {finding['rule_id']} {finding['file'] or ''} {finding['message']}")
    if not reviews:
        lines.append("  none")
    return "\n".join(lines)


def render_json(audit: dict[str, Any]) -> str:
    return json.dumps(audit, ensure_ascii=False, indent=2, default=str)


def render_markdown(audit: dict[str, Any]) -> str:
    score = audit["score"] or {}
    lines = [
        f"# AES Audit {audit['audit_id']}",
        "",
        f"- Project: `{audit['project_id']}`",
        f"- Standard Release: `{audit['standard_release']}`",
        f"- Standard Snapshot: `{audit['standard_snapshot']}` (fingerprint `{audit['standard_fingerprint'][:12]}`)",
        f"- Profiles: {', '.join(audit['profile_ids'])}",
        f"- Status: **{score.get('overall_status', 'UNKNOWN')}**",
        "",
        "## Score",
        "",
        "| Metric | Value |",
        "| --- | --- |",
        f"| MUST passed | {score.get('must_passed', 0)}/{score.get('must_total', 0)} |",
        f"| MUST failed | {score.get('must_failed', 0)} |",
        f"| SHOULD passed | {score.get('should_passed', 0)}/{score.get('should_total', 0)} |",
        f"| SHOULD failed | {score.get('should_failed', 0)} |",
        f"| Coverage | {score.get('coverage', 0):.1%} |",
        f"| Review Required | {score.get('review_required', 0)} |",
        f"| Not Checked | {score.get('not_checked', 0)} |",
        f"| Validator Errors | {score.get('validator_errors', 0)} |",
        f"| Overall Score | {score.get('overall_score', 0):.2f} |",
        "",
        "## Findings",
        "",
        "| Status | Rule | File:Line | Message |",
        "| --- | --- | --- | --- |",
    ]
    for finding in audit["findings"]:
        location = f"{finding['file']}:{finding['start_line'] or ''}"
        message = finding["message"].replace("|", "\\|")
        lines.append(
            f"| {finding['status']} | {finding['rule_id']} | `{location}` | {message} |"
        )
    return "\n".join(lines)


def render_html(audit: dict[str, Any]) -> str:
    """Local static HTML; all project text is escaped."""
    score = audit["score"] or {}
    rows: list[str] = []
    for finding in audit["findings"]:
        location = f"{html.escape(finding['file'])}:{finding['start_line'] or ''}"
        excerpts = [
            html.escape(evidence["excerpt"])
            for evidence in finding["evidence"]
            if evidence.get("excerpt")
        ]
        evidence_cell = "<br>".join(f"<code>{excerpt}</code>" for excerpt in excerpts[:3])
        rows.append(
            "<tr>"
            f"<td>{html.escape(finding['status'])}</td>"
            f"<td>{html.escape(finding['rule_id'])}</td>"
            f"<td>{html.escape(finding['severity'])}</td>"
            f"<td><code>{location}</code></td>"
            f"<td>{html.escape(finding['message'])}</td>"
            f"<td>{evidence_cell}</td>"
            "</tr>"
        )
    return (
        "<!DOCTYPE html>\n<html lang=\"zh-CN\"><head><meta charset=\"utf-8\">"
        "<title>AES Audit Report</title></head><body>"
        f"<h1>AES Audit {html.escape(audit['audit_id'])}</h1>"
        f"<p>Project: <code>{html.escape(audit['project_id'])}</code> — "
        f"Standard {html.escape(audit['standard_release'])} — "
        f"Status <strong>{html.escape(score.get('overall_status', 'UNKNOWN'))}</strong></p>"
        "<table border=\"1\"><thead><tr><th>Status</th><th>Rule</th>"
        "<th>Severity</th><th>Location</th><th>Message</th><th>Evidence</th></tr></thead><tbody>"
        + "".join(rows)
        + "</tbody></table></body></html>"
    )


def render_sarif(audit: dict[str, Any]) -> str:
    """SARIF 2.1.0 with AES rule ids and relative URIs."""
    rules_by_id: dict[str, dict[str, Any]] = {}
    results: list[dict[str, Any]] = []
    for finding in audit["findings"]:
        rule_id = finding["rule_id"]
        if rule_id not in rules_by_id:
            rules_by_id[rule_id] = {
                "id": rule_id,
                "shortDescription": {"text": finding["title"]},
                "properties": {
                    "severity": finding["severity"],
                    "aes_rule_version": finding["rule_version"],
                },
            }
        level = {
            "FAIL": "error",
            "WARNING": "warning",
            "REVIEW_REQUIRED": "note",
            "ERROR": "error",
            "PASS": "none",
            "NOT_CHECKED": "note",
            "NOT_APPLICABLE": "none",
            "EXEMPTED": "note",
        }.get(finding["status"], "note")
        location = None
        if finding["file"]:
            uri = urllib.parse.quote(finding["file"].replace("\\", "/"))
            region = (
                {"startLine": finding["start_line"]}
                if finding["start_line"]
                else None
            )
            location = {
                "physicalLocation": {
                    "artifactLocation": {"uri": uri},
                    "region": region or {},
                }
            }
        results.append(
            {
                "ruleId": rule_id,
                "level": level,
                "message": {"text": finding["message"]},
                "locations": [location] if location else [],
            }
        )
    sarif = {
        "$schema": "https://json.schemastore.org/sarif-2.1.0.json",
        "version": "2.1.0",
        "runs": [
            {
                "tool": {
                    "driver": {
                        "name": "AES Lab Static Validator",
                        "informationUri": "https://aes-lab.dev",
                        "version": audit.get("validator_version", "0.1.0"),
                        "rules": list(rules_by_id.values()),
                    }
                },
                "results": results,
            }
        ],
    }
    return json.dumps(sarif, ensure_ascii=False, indent=2, default=str)
