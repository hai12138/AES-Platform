"""Evaluation and combined-assurance report renderers."""

from __future__ import annotations

import html
import json
from typing import Any


def render_evaluation_terminal(run: dict[str, Any]) -> str:
    return (
        f"Evaluation Run: {run['evaluation_run_id']}\n"
        f"Project: {run['project_id']}\n"
        f"Dataset: {run['dataset_id']} v{run['dataset_version']}\n"
        f"Status: {run['status']}\n"
        f"Passed: {run['gate_summary'].get('passed', 0)}/{run['gate_summary'].get('total_cases', 0)}\n"
        f"Deterministic Score: {run['deterministic_score']}\n"
        f"Trace Completeness: {run['trace_completeness']}\n"
    )


def render_evaluation_json(run: dict[str, Any]) -> str:
    return json.dumps(run, ensure_ascii=False, indent=2, default=str)


def render_evaluation_markdown(run: dict[str, Any]) -> str:
    lines = [
        f"# Evaluation Run {run['evaluation_run_id']}",
        "",
        f"- Project: `{run['project_id']}`",
        f"- Dataset: `{run['dataset_id']}` v{run['dataset_version']}",
        f"- Adapter: `{run['runtime_adapter']}`",
        f"- Status: **{run['status']}**",
        f"- Deterministic Score: {run['deterministic_score']}",
        f"- Trace Completeness: {run['trace_completeness']}",
        "",
        "## Case Summary",
        "",
        "| Status | Count |",
        "| --- | --- |",
    ]
    for status, count in sorted(run.get("case_counts", {}).items()):
        lines.append(f"| {status} | {count} |")
    return "\n".join(lines)


def render_evaluation_html(run: dict[str, Any]) -> str:
    rows = "".join(
        f"<tr><td>{html.escape(status)}</td><td>{count}</td></tr>"
        for status, count in sorted(run.get("case_counts", {}).items())
    )
    return (
        "<!DOCTYPE html><html lang=\"zh-CN\"><head><meta charset=\"utf-8\">"
        "<title>Evaluation Report</title></head><body>"
        f"<h1>Evaluation {html.escape(run['evaluation_run_id'])}</h1>"
        f"<p>Status <strong>{html.escape(run['status'])}</strong> — "
        f"score {run['deterministic_score']}</p>"
        "<table border=\"1\"><thead><tr><th>Status</th><th>Count</th></tr></thead>"
        f"<tbody>{rows}</tbody></table></body></html>"
    )


def render_assurance(
    audit: dict[str, Any] | None,
    evaluation: dict[str, Any] | None,
    *,
    format: str = "terminal",
) -> str:
    report = build_assurance(audit, evaluation)
    if format == "json":
        return json.dumps(report, ensure_ascii=False, indent=2, default=str)
    if format == "markdown":
        return _assurance_markdown(report)
    if format == "html":
        return _assurance_html(report)
    return _assurance_terminal(report)


def build_assurance(
    audit: dict[str, Any] | None,
    evaluation: dict[str, Any] | None,
) -> dict[str, Any]:
    static_score = (audit or {}).get("score") or {}
    eval_gate = (evaluation or {}).get("gate_summary") or {}
    return {
        "audit_id": (audit or {}).get("audit_id", ""),
        "evaluation_run_id": (evaluation or {}).get("evaluation_run_id", ""),
        "standard": (audit or {}).get("standard_release", ""),
        "static": {
            "must_total": static_score.get("must_total", 0),
            "must_passed": static_score.get("must_passed", 0),
            "must_failed": static_score.get("must_failed", 0),
            "coverage": static_score.get("coverage", 0.0),
            "review_required": static_score.get("review_required", 0),
            "not_checked": static_score.get("not_checked", 0),
            "overall_status": static_score.get("overall_status", ""),
        },
        "runtime": {
            "total_cases": eval_gate.get("total_cases", 0),
            "passed": eval_gate.get("passed", 0),
            "pass_rate": eval_gate.get("pass_rate", 0.0),
            "case_counts": (evaluation or {}).get("case_counts", {}),
            "trace_completeness": (evaluation or {}).get("trace_completeness", 0.0),
            "deterministic_score": (evaluation or {}).get("deterministic_score", 0.0),
        },
        "conflicts": _assurance_conflicts(audit, evaluation),
        "overall_confidence": _assurance_confidence(audit, evaluation),
    }


def _assurance_conflicts(
    audit: dict[str, Any] | None, evaluation: dict[str, Any] | None
) -> list[str]:
    conflicts: list[str] = []
    if not audit or not evaluation:
        return conflicts
    static_status = (audit.get("score") or {}).get("overall_status", "")
    runtime_status = evaluation.get("status", "")
    if static_status == "FAILED" and runtime_status == "COMPLETED":
        conflicts.append("static audit failed while runtime evaluation completed")
    if runtime_status != "COMPLETED":
        conflicts.append(f"runtime evaluation incomplete: {runtime_status}")
    return conflicts


def _assurance_confidence(
    audit: dict[str, Any] | None, evaluation: dict[str, Any] | None
) -> float:
    confidence = 1.0
    if not audit:
        confidence -= 0.3
    if not evaluation:
        confidence -= 0.3
    elif evaluation.get("trace_completeness", 0) < 0.5:
        confidence -= 0.2
    if audit and (audit.get("score") or {}).get("validator_errors", 0):
        confidence -= 0.2
    return max(0.0, round(confidence, 2))


def _assurance_terminal(report: dict[str, Any]) -> str:
    static = report["static"]
    runtime = report["runtime"]
    lines = [
        f"Combined Assurance: {report['audit_id'] or '(no audit)'} + "
        f"{report['evaluation_run_id'] or '(no evaluation)'}",
        f"Standard: {report['standard']}",
        f"Static MUST: {static['must_passed']}/{static['must_total']} passed, "
        f"{static['must_failed']} failed",
        f"Static Coverage: {static['coverage']:.1%}",
        f"Runtime Cases: {runtime['passed']}/{runtime['total_cases']} passed",
        f"Runtime Score: {runtime['deterministic_score']}",
        f"Trace Completeness: {runtime['trace_completeness']:.1%}",
        f"Overall Confidence: {report['overall_confidence']}",
    ]
    if report["conflicts"]:
        lines.append("Conflicts:")
        lines.extend(f"  - {conflict}" for conflict in report["conflicts"])
    return "\n".join(lines)


def _assurance_markdown(report: dict[str, Any]) -> str:
    static = report["static"]
    runtime = report["runtime"]
    return (
        f"# Combined Assurance Report\n\n"
        f"- Audit: `{report['audit_id'] or '—'}`\n"
        f"- Evaluation: `{report['evaluation_run_id'] or '—'}`\n"
        f"- Standard: `{report['standard']}`\n"
        f"- Overall Confidence: **{report['overall_confidence']}**\n\n"
        "## Static\n\n"
        f"- MUST passed: {static['must_passed']}/{static['must_total']}\n"
        f"- MUST failed: {static['must_failed']}\n"
        f"- Coverage: {static['coverage']:.1%}\n"
        f"- Review Required: {static['review_required']}\n\n"
        "## Runtime\n\n"
        f"- Cases passed: {runtime['passed']}/{runtime['total_cases']}\n"
        f"- Deterministic score: {runtime['deterministic_score']}\n"
        f"- Trace completeness: {runtime['trace_completeness']:.1%}\n"
    )


def _assurance_html(report: dict[str, Any]) -> str:
    static = report["static"]
    runtime = report["runtime"]
    return (
        "<!DOCTYPE html><html lang=\"zh-CN\"><head><meta charset=\"utf-8\">"
        "<title>Combined Assurance Report</title></head><body>"
        "<h1>Combined Assurance Report</h1>"
        f"<p>Audit <code>{html.escape(report['audit_id'] or '—')}</code> + "
        f"Evaluation <code>{html.escape(report['evaluation_run_id'] or '—')}</code></p>"
        "<h2>Static</h2>"
        f"<p>MUST {static['must_passed']}/{static['must_total']} passed, "
        f"{static['must_failed']} failed; coverage {static['coverage']:.1%}</p>"
        "<h2>Runtime</h2>"
        f"<p>Cases {runtime['passed']}/{runtime['total_cases']} passed; "
        f"score {runtime['deterministic_score']}</p>"
        f"<p>Confidence: {report['overall_confidence']}</p>"
        "</body></html>"
    )
