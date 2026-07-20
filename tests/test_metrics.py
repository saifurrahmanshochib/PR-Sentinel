from __future__ import annotations

from pr_sentinel.metrics import MetricsStore
from pr_sentinel.models import AnalysisResult, Finding, RiskLevel, Severity


def _result(score: int, level: RiskLevel, findings: list[Finding]) -> AnalysisResult:
    return AnalysisResult(
        findings=findings,
        risk_score=score,
        risk_level=level,
        stats={
            "files_changed": 2,
            "lines_added": 10,
            "lines_removed": 3,
            "findings": len(findings),
        },
    )


def _finding(analyzer: str, severity: Severity = Severity.WARN) -> Finding:
    return Finding(analyzer=analyzer, severity=severity, message="m", weight=1)


def test_record_and_summary(tmp_path):
    db = tmp_path / "m.db"
    with MetricsStore(db) as store:
        store.record("octo/demo", 1, _result(70, RiskLevel.HIGH, [_finding("secrets")]), at=100)
        store.record(
            "octo/demo",
            2,
            _result(10, RiskLevel.LOW, [_finding("churn"), _finding("churn")]),
            at=200,
        )
        summary = store.summary()

    assert summary.runs == 2
    assert summary.avg_risk_score == 40.0
    assert summary.level_counts == {"high": 1, "low": 1}
    assert summary.findings_by_analyzer == {"churn": 2, "secrets": 1}
    # Most recent first.
    assert [r.pr_number for r in summary.recent] == [2, 1]


def test_summary_filters_by_repo(tmp_path):
    db = tmp_path / "m.db"
    with MetricsStore(db) as store:
        store.record("a/x", 1, _result(50, RiskLevel.MEDIUM, []), at=1)
        store.record("b/y", 1, _result(90, RiskLevel.HIGH, []), at=2)
        assert store.summary("a/x").runs == 1
        assert store.summary("a/x").avg_risk_score == 50.0


def test_empty_summary(tmp_path):
    with MetricsStore(tmp_path / "m.db") as store:
        assert store.summary().runs == 0


def test_persists_across_connections(tmp_path):
    db = tmp_path / "m.db"
    with MetricsStore(db) as store:
        store.record("a/x", 1, _result(50, RiskLevel.MEDIUM, []), at=1)
    with MetricsStore(db) as store:
        assert store.summary().runs == 1
