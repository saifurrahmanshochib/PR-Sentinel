from __future__ import annotations

from pr_sentinel.analysis.coverage import CoverageHeuristic
from pr_sentinel.models import Severity
from tests.conftest import make_context


def _changed(*paths: str) -> str:
    chunks = []
    for path in paths:
        chunks.append(
            f"diff --git a/{path} b/{path}\n--- a/{path}\n+++ b/{path}\n@@ -1,0 +1,1 @@\n+x = 1\n"
        )
    return "".join(chunks)


def test_source_without_any_test_change_is_warned():
    findings = CoverageHeuristic().analyze(make_context(_changed("app/service.py")))
    assert len(findings) == 1
    assert findings[0].severity is Severity.WARN
    assert findings[0].file == "app/service.py"


def test_matching_test_change_clears_finding():
    diff = _changed("app/service.py", "tests/test_service.py")
    assert CoverageHeuristic().analyze(make_context(diff)) == []


def test_unrelated_test_change_downgrades_to_info():
    diff = _changed("app/service.py", "tests/test_other.py")
    findings = CoverageHeuristic().analyze(make_context(diff))
    assert len(findings) == 1
    assert findings[0].severity is Severity.INFO


def test_test_files_themselves_not_flagged():
    findings = CoverageHeuristic().analyze(make_context(_changed("tests/test_service.py")))
    assert findings == []
