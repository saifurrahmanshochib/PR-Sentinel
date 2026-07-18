from __future__ import annotations

import pytest

from pr_sentinel.analysis.secrets import SecretScanner, shannon_entropy
from pr_sentinel.models import Severity
from tests.conftest import make_context


def _diff_adding(line: str) -> str:
    return (
        "diff --git a/config.py b/config.py\n"
        "--- a/config.py\n"
        "+++ b/config.py\n"
        "@@ -1,0 +1,1 @@\n"
        f"+{line}\n"
    )


@pytest.mark.parametrize(
    "line",
    [
        'aws_key = "AKIAIOSFODNN7EXAMPLE"',
        "token = ghp_" + "a" * 36,
        "-----BEGIN RSA PRIVATE KEY-----",
        "google = AIza" + "b" * 35,
    ],
)
def test_detects_known_secret_patterns(line):
    ctx = make_context(_diff_adding(line))
    findings = SecretScanner().analyze(ctx)
    assert findings, f"expected a finding for: {line}"
    assert all(f.severity is Severity.CRITICAL for f in findings)


def test_high_entropy_assignment_flagged():
    ctx = make_context(_diff_adding('api_key = "j8Q3zR7pL2wX9bN4tV6yH1cM5kD0aF"'))
    findings = SecretScanner().analyze(ctx)
    assert len(findings) == 1
    assert "high-entropy" in findings[0].message.lower()


def test_low_entropy_assignment_ignored():
    ctx = make_context(_diff_adding('password = "aaaaaaaaaaaaaaaa"'))
    assert SecretScanner().analyze(ctx) == []


def test_non_secret_line_ignored():
    ctx = make_context(_diff_adding("total = compute_total(items)"))
    assert SecretScanner().analyze(ctx) == []


def test_removed_lines_not_scanned():
    diff = (
        "diff --git a/config.py b/config.py\n"
        "--- a/config.py\n"
        "+++ b/config.py\n"
        "@@ -1,1 +1,0 @@\n"
        '-aws_key = "AKIAIOSFODNN7EXAMPLE"\n'
    )
    assert SecretScanner().analyze(make_context(diff)) == []


def test_shannon_entropy_bounds():
    assert shannon_entropy("") == 0.0
    assert shannon_entropy("aaaa") == 0.0
    assert shannon_entropy("abcd") == pytest.approx(2.0)
