"""Cyclomatic-complexity analysis of changed Python files.

Uses ``radon`` to compute per-function cyclomatic complexity on the *new*
content of each changed ``.py`` file. Only functions whose line range overlaps
a line added in the diff are reported, so an unrelated complex function
elsewhere in the file does not raise noise on every PR that touches it.
"""

from __future__ import annotations

from pathlib import PurePosixPath

from radon.complexity import cc_visit
from radon.visitors import Function

from pr_sentinel.analysis.base import AnalysisContext
from pr_sentinel.diffparse import DiffFile
from pr_sentinel.models import Finding, Severity


class ComplexityAnalyzer:
    name = "complexity"

    def analyze(self, ctx: AnalysisContext) -> list[Finding]:
        findings: list[Finding] = []

        for file in ctx.relevant_files():
            if file.is_deleted or file.is_binary:
                continue
            if PurePosixPath(file.path).suffix != ".py":
                continue

            threshold = ctx.config.thresholds_for(file.path).max_complexity
            weight = ctx.config.weights_for(file.path).complexity

            source = ctx.read_new_file(file.path)
            if source is None:
                continue

            try:
                blocks = cc_visit(source)
            except SyntaxError:
                # New content doesn't parse — not this analyzer's job to report.
                continue

            touched = self._added_line_numbers(file)
            for block in blocks:
                if not isinstance(block, Function):
                    continue
                if block.complexity <= threshold:
                    continue
                if not self._overlaps(block, touched):
                    continue

                severity = Severity.WARN if block.complexity <= threshold * 2 else Severity.CRITICAL
                over = block.complexity - threshold
                findings.append(
                    Finding(
                        analyzer=self.name,
                        severity=severity,
                        message=(
                            f"'{block.name}' has cyclomatic complexity "
                            f"{block.complexity} (> {threshold})"
                        ),
                        file=file.path,
                        line=block.lineno,
                        # Weight scales with how far over threshold we are.
                        weight=weight + over,
                    )
                )
        return findings

    @staticmethod
    def _added_line_numbers(file: DiffFile) -> set[int]:
        return {ln.new_lineno for ln in file.added_lines if ln.new_lineno is not None}

    @staticmethod
    def _overlaps(block: Function, touched: set[int]) -> bool:
        start = block.lineno
        end = getattr(block, "endline", None) or block.lineno
        return any(start <= n <= end for n in touched)
