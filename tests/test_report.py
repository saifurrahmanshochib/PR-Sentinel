from __future__ import annotations

import json

from pr_sentinel.models import AnalysisResult, Finding, RiskLevel, Severity
from pr_sentinel.report import COMMENT_MARKER, render_html, render_json, render_markdown


def _result() -> AnalysisResult:
    return AnalysisResult(
        findings=[
            Finding(
                analyzer="secrets",
                severity=Severity.CRITICAL,
                message="Possible AWS access key ID committed",
                file="app/config.py",
                line=12,
                weight=50,
            )
        ],
        risk_score=100,
        risk_level=RiskLevel.HIGH,
        stats={"files_changed": 1, "lines_added": 5, "lines_removed": 0, "findings": 1},
    )


def test_markdown_has_marker_and_summary():
    md = render_markdown(_result())
    assert md.startswith(COMMENT_MARKER)
    assert "High risk (100/100)" in md
    assert "app/config.py" in md
    assert "secrets" in md


def test_markdown_clean_result():
    clean = AnalysisResult(risk_level=RiskLevel.LOW, stats={"files_changed": 1})
    md = render_markdown(clean)
    assert "No issues detected" in md


def test_json_round_trips():
    payload = json.loads(render_json(_result()))
    assert payload["risk_level"] == "high"
    assert payload["findings"][0]["analyzer"] == "secrets"


def test_html_is_self_contained_and_escaped():
    result = _result()
    result.findings[0].message = "danger <script>alert(1)</script>"
    html_doc = render_html(result)
    assert html_doc.startswith("<!doctype html>")
    assert "HIGH RISK" in html_doc
    assert "100/100" in html_doc
    # No external resources, and user text is escaped.
    assert "http://" not in html_doc and "https://" not in html_doc
    assert "<script>alert" not in html_doc
    assert "&lt;script&gt;" in html_doc


def test_html_clean_result():
    clean = AnalysisResult(risk_level=RiskLevel.LOW, stats={"files_changed": 0})
    assert "No issues detected" in render_html(clean)
