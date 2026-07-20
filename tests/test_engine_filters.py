from __future__ import annotations

from pr_sentinel.analysis.engine import run_analysis
from pr_sentinel.config import Config
from pr_sentinel.models import Severity
from tests.conftest import make_context

_DIFF = (
    "diff --git a/mod.py b/mod.py\n"
    "--- a/mod.py\n"
    "+++ b/mod.py\n"
    "@@ -1,0 +1,3 @@\n"
    '+print("keep")\n'
    '+print("drop")  # pr-sentinel: ignore\n'
    "+x = 1  # TODO: later\n"
)


def test_inline_suppression_drops_marked_line():
    result = run_analysis(make_context(_DIFF))
    debug_lines = {f.line for f in result.findings if f.analyzer == "debug_leftovers"}
    # print on line 1 kept; print on line 2 suppressed by the inline marker.
    assert 1 in debug_lines
    assert 2 not in debug_lines


def test_suppression_can_be_disabled():
    config = Config(honor_suppressions=False)
    result = run_analysis(make_context(_DIFF, config=config))
    debug_lines = {f.line for f in result.findings if f.analyzer == "debug_leftovers"}
    assert {1, 2} <= debug_lines


def test_min_severity_filters_info():
    config = Config(min_severity=Severity.WARN)
    result = run_analysis(make_context(_DIFF, config=config))
    assert all(f.severity >= Severity.WARN for f in result.findings)
    assert not any("TODO" in f.message for f in result.findings)


def test_custom_secret_pattern_flagged():
    config = Config(custom_secret_patterns=[r"INTERNAL-[0-9]{6}"])
    diff = (
        "diff --git a/c.py b/c.py\n"
        "--- a/c.py\n"
        "+++ b/c.py\n"
        "@@ -1,0 +1,1 @@\n"
        '+token = "INTERNAL-123456"\n'
    )
    result = run_analysis(make_context(diff, config=config))
    assert any(f.analyzer == "secrets" for f in result.findings)


def test_invalid_custom_pattern_is_ignored():
    # A broken regex must not crash analysis.
    config = Config(custom_secret_patterns=["([unclosed"])
    result = run_analysis(make_context(_DIFF, config=config))
    assert isinstance(result.risk_score, int)
