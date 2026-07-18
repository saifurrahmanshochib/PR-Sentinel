from __future__ import annotations

import pytest

from pr_sentinel.analysis.debug_leftovers import DebugLeftoverScanner
from pr_sentinel.models import Severity
from tests.conftest import make_context


def _diff_adding(*lines: str) -> str:
    header = (
        f"diff --git a/mod.py b/mod.py\n--- a/mod.py\n+++ b/mod.py\n@@ -1,0 +1,{len(lines)} @@\n"
    )
    return header + "".join(f"+{line}\n" for line in lines)


@pytest.mark.parametrize(
    ("line", "severity"),
    [
        ("breakpoint()", Severity.CRITICAL),
        ("import pdb", Severity.CRITICAL),
        ("pdb.set_trace()", Severity.CRITICAL),
        ("print('hi')", Severity.WARN),
        ("# TODO: fix this", Severity.INFO),
    ],
)
def test_flags_leftovers(line, severity):
    findings = DebugLeftoverScanner().analyze(make_context(_diff_adding(line)))
    assert any(f.severity is severity for f in findings)


def test_print_inside_comment_is_ignored_for_warn():
    findings = DebugLeftoverScanner().analyze(make_context(_diff_adding("# print(x) old note")))
    # The commented print() must not raise a WARN; the TODO-style rule also
    # shouldn't fire here since there's no TODO marker.
    assert all(f.severity is not Severity.WARN for f in findings)


def test_clean_line_no_findings():
    findings = DebugLeftoverScanner().analyze(make_context(_diff_adding("x = compute(y)")))
    assert findings == []
