"""Flag debugging leftovers and unresolved markers added in a diff."""

from __future__ import annotations

import re

from pr_sentinel.analysis.base import AnalysisContext
from pr_sentinel.models import Finding, Severity

# (label, severity, pattern). Patterns match added source lines.
_RULES: list[tuple[str, Severity, re.Pattern[str]]] = [
    ("breakpoint()", Severity.CRITICAL, re.compile(r"\bbreakpoint\s*\(")),
    ("pdb.set_trace()", Severity.CRITICAL, re.compile(r"\b(?:pdb|ipdb)\.set_trace\s*\(")),
    ("import pdb", Severity.CRITICAL, re.compile(r"\bimport\s+i?pdb\b")),
    ("debugger statement", Severity.CRITICAL, re.compile(r"\bdebugger\s*;")),
    ("leftover print()", Severity.WARN, re.compile(r"(?<![.\w])print\s*\(")),
    ("console.log", Severity.WARN, re.compile(r"\bconsole\.log\s*\(")),
    ("TODO/FIXME/XXX/HACK", Severity.INFO, re.compile(r"\b(TODO|FIXME|XXX|HACK)\b")),
]

_COMMENT_MARKERS = ("#", "//", "*")


class DebugLeftoverScanner:
    name = "debug_leftovers"

    def analyze(self, ctx: AnalysisContext) -> list[Finding]:
        findings: list[Finding] = []

        for file in ctx.relevant_files():
            if file.is_binary:
                continue
            weight = ctx.config.weights_for(file.path).debug_leftovers
            for line in file.added_lines:
                stripped = line.content.strip()
                for label, severity, pattern in _RULES:
                    if not pattern.search(line.content):
                        continue
                    # Don't flag print/console.log that are only inside comments.
                    if severity is Severity.WARN and stripped.startswith(_COMMENT_MARKERS):
                        continue
                    findings.append(
                        Finding(
                            analyzer=self.name,
                            severity=severity,
                            message=f"{label} added",
                            file=file.path,
                            line=line.new_lineno,
                            weight=weight,
                        )
                    )
        return findings
