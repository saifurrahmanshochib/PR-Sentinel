from __future__ import annotations

import pytest

from pr_sentinel.config import Config
from pr_sentinel.models import Finding, RiskLevel, Severity
from pr_sentinel.scoring import compute_level, compute_score


def _finding(analyzer: str, weight: int) -> Finding:
    return Finding(analyzer=analyzer, severity=Severity.WARN, message="m", weight=weight)


def test_score_is_sum_clamped_to_100():
    findings = [_finding("churn", 60), _finding("complexity", 60)]
    assert compute_score(findings, Config()) == 100


def test_negative_weights_ignored():
    assert compute_score([_finding("x", -5)], Config()) == 0


@pytest.mark.parametrize(
    ("score", "expected"),
    [
        (0, RiskLevel.LOW),
        (20, RiskLevel.LOW),
        (21, RiskLevel.MEDIUM),
        (60, RiskLevel.MEDIUM),
        (61, RiskLevel.HIGH),
    ],
)
def test_level_bands(score, expected):
    assert compute_level(score, [], Config()) is expected


def test_secret_forces_high_regardless_of_score():
    findings = [Finding(analyzer="secrets", severity=Severity.CRITICAL, message="m", weight=0)]
    assert compute_level(0, findings, Config()) is RiskLevel.HIGH
