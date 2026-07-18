"""Composite risk scoring.

The score is a transparent, weighted sum of finding weights, clamped to
[0, 100] and bucketed into a :class:`RiskLevel`. A committed secret is treated
as categorically serious and forces the HIGH band regardless of the numeric
score. The formula is intentionally simple so a PR author can reason about it.
"""

from __future__ import annotations

from pr_sentinel.config import Config
from pr_sentinel.models import Finding, RiskLevel


def compute_score(findings: list[Finding], config: Config) -> int:
    total = sum(max(0, f.weight) for f in findings)
    return min(100, total)


def compute_level(score: int, findings: list[Finding], config: Config) -> RiskLevel:
    if any(f.analyzer == "secrets" for f in findings):
        return RiskLevel.HIGH

    bands = config.risk_bands
    if score <= bands.low_max:
        return RiskLevel.LOW
    if score <= bands.medium_max:
        return RiskLevel.MEDIUM
    return RiskLevel.HIGH
