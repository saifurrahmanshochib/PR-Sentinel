from __future__ import annotations

from pr_sentinel.analysis.churn import ChurnAnalyzer
from pr_sentinel.config import Config
from tests.conftest import make_context


def _big_diff(added: int) -> str:
    body = "".join(f"+line {i}\n" for i in range(added))
    return (
        f"diff --git a/big.py b/big.py\n--- a/big.py\n+++ b/big.py\n@@ -1,0 +1,{added} @@\n" + body
    )


def test_large_pr_flagged():
    config = Config()
    config.thresholds.max_pr_lines = 10
    findings = ChurnAnalyzer().analyze(make_context(_big_diff(25), config=config))
    assert len(findings) == 1
    assert "Large PR" in findings[0].message
    # 25 lines / 10 threshold => 2x weight scaling.
    assert findings[0].weight == config.weights.churn * 2


def test_small_pr_not_flagged():
    config = Config()
    config.thresholds.max_pr_lines = 400
    assert ChurnAnalyzer().analyze(make_context(_big_diff(5), config=config)) == []


def test_wide_pr_flagged():
    config = Config()
    config.thresholds.max_files = 1
    diff = _big_diff(2) + (
        "diff --git a/second.py b/second.py\n"
        "--- a/second.py\n"
        "+++ b/second.py\n"
        "@@ -1,0 +1,1 @@\n"
        "+y = 2\n"
    )
    findings = ChurnAnalyzer().analyze(make_context(diff, config=config))
    assert any("Wide PR" in f.message for f in findings)
