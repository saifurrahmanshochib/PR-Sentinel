from __future__ import annotations

from pathlib import Path

from pr_sentinel.analysis.engine import run_analysis
from pr_sentinel.config import Config
from pr_sentinel.models import RiskLevel
from tests.conftest import make_context

FIXTURE = (Path(__file__).parent / "fixtures" / "sample.diff").read_text()


def test_end_to_end_on_fixture():
    result = run_analysis(make_context(FIXTURE))
    # The fixture adds an AWS key -> secrets finding -> HIGH risk.
    assert result.risk_level is RiskLevel.HIGH
    analyzers = {f.analyzer for f in result.findings}
    assert "secrets" in analyzers
    assert "debug_leftovers" in analyzers  # print() + TODO
    assert result.stats["files_changed"] == 2


def test_findings_sorted_most_severe_first():
    result = run_analysis(make_context(FIXTURE))
    severities = [f.severity for f in result.findings]
    assert severities == sorted(severities, reverse=True)


def test_disabled_check_is_skipped():
    config = Config()
    config.checks.secrets = False
    result = run_analysis(make_context(FIXTURE, config=config))
    assert "secrets" not in {f.analyzer for f in result.findings}


def test_ignored_paths_excluded():
    config = Config()
    config.ignore.paths = ["app/**"]
    result = run_analysis(make_context(FIXTURE, config=config))
    assert result.stats["files_changed"] == 0
    assert result.findings == []


def test_clean_diff_is_low_risk():
    diff = (
        "diff --git a/app/util.py b/app/util.py\n"
        "--- a/app/util.py\n"
        "+++ b/app/util.py\n"
        "@@ -1,0 +1,1 @@\n"
        "+CONSTANT = 42\n"
        "diff --git a/tests/test_util.py b/tests/test_util.py\n"
        "--- a/tests/test_util.py\n"
        "+++ b/tests/test_util.py\n"
        "@@ -1,0 +1,1 @@\n"
        "+assert True\n"
    )
    result = run_analysis(make_context(diff))
    assert result.risk_level is RiskLevel.LOW
    assert result.findings == []
