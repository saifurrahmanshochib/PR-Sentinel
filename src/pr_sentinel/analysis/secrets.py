"""Detect secrets newly introduced in a diff.

Combines high-signal regex patterns (provider-specific token shapes) with a
Shannon-entropy fallback for generic high-randomness strings assigned to
suspicious-looking keys. Only *added* lines are scanned — pre-existing secrets
are out of scope for a PR reviewer.
"""

from __future__ import annotations

import math
import re

from pr_sentinel.analysis.base import AnalysisContext
from pr_sentinel.models import Finding, Severity

# (label, compiled pattern). Ordered high-confidence first.
_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("AWS access key ID", re.compile(r"\b(A3T[A-Z0-9]|AKIA|AGPA|AIDA|AROA|ASIA)[A-Z0-9]{16}\b")),
    ("GitHub token", re.compile(r"\bgh[pousr]_[A-Za-z0-9]{36,}\b")),
    ("Slack token", re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,}\b")),
    ("Google API key", re.compile(r"\bAIza[0-9A-Za-z_\-]{35}\b")),
    ("Stripe secret key", re.compile(r"\b(sk|rk)_(live|test)_[0-9A-Za-z]{16,}\b")),
    (
        "private key block",
        re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH |DSA |PGP )?PRIVATE KEY-----"),
    ),
    ("JWT", re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\b")),
]

# key = "value" style assignments worth entropy-checking.
_ASSIGNMENT_RE = re.compile(
    r"""(?ix)
    (?P<key>\w*(?:secret|token|passwd|password|api[_-]?key|access[_-]?key|private[_-]?key)\w*)
    \s*[:=]\s*
    ['"]?(?P<value>[A-Za-z0-9+/=_\-]{16,})['"]?
    """
)


def shannon_entropy(value: str) -> float:
    """Bits of entropy per character."""
    if not value:
        return 0.0
    counts: dict[str, int] = {}
    for char in value:
        counts[char] = counts.get(char, 0) + 1
    length = len(value)
    return -sum((c / length) * math.log2(c / length) for c in counts.values())


def _compile_custom(patterns: list[str]) -> list[tuple[str, re.Pattern[str]]]:
    """Compile user-supplied secret regexes, skipping any that don't compile."""
    compiled: list[tuple[str, re.Pattern[str]]] = []
    for raw in patterns:
        try:
            compiled.append(("custom secret pattern", re.compile(raw)))
        except re.error:
            continue
    return compiled


class SecretScanner:
    name = "secrets"

    def analyze(self, ctx: AnalysisContext) -> list[Finding]:
        findings: list[Finding] = []
        patterns = _PATTERNS + _compile_custom(ctx.config.custom_secret_patterns)

        for file in ctx.relevant_files():
            if file.is_binary:
                continue
            weight = ctx.config.weights_for(file.path).secrets
            entropy_floor = ctx.config.thresholds_for(file.path).secret_entropy
            for line in file.added_lines:
                findings.extend(
                    self._scan_line(
                        file.path, line.new_lineno, line.content, weight, entropy_floor, patterns
                    )
                )
        return findings

    def _scan_line(
        self,
        path: str,
        lineno: int | None,
        content: str,
        weight: int,
        entropy_floor: float,
        patterns: list[tuple[str, re.Pattern[str]]],
    ) -> list[Finding]:
        findings: list[Finding] = []

        for label, pattern in patterns:
            if pattern.search(content):
                findings.append(
                    Finding(
                        analyzer=self.name,
                        severity=Severity.CRITICAL,
                        message=f"Possible {label} committed",
                        file=path,
                        line=lineno,
                        weight=weight,
                    )
                )

        # Only run the entropy heuristic when a pattern hasn't already fired,
        # to avoid duplicate findings on the same line.
        if not findings:
            match = _ASSIGNMENT_RE.search(content)
            if match and shannon_entropy(match.group("value")) >= entropy_floor:
                findings.append(
                    Finding(
                        analyzer=self.name,
                        severity=Severity.CRITICAL,
                        message=(
                            f"High-entropy value assigned to '{match.group('key')}' "
                            "— looks like a hardcoded secret"
                        ),
                        file=path,
                        line=lineno,
                        weight=weight,
                    )
                )
        return findings
