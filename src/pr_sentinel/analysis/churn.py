"""Flag oversized pull requests by line churn and file spread."""

from __future__ import annotations

from pr_sentinel.analysis.base import AnalysisContext
from pr_sentinel.models import Finding, Severity


class ChurnAnalyzer:
    name = "churn"

    def analyze(self, ctx: AnalysisContext) -> list[Finding]:
        files = ctx.relevant_files()
        total_added = sum(f.added_count for f in files)
        total_removed = sum(f.removed_count for f in files)
        total_lines = total_added + total_removed
        file_count = len([f for f in files if not f.is_binary])

        findings: list[Finding] = []
        thresholds = ctx.config.thresholds
        weight = ctx.config.weights.churn

        if total_lines > thresholds.max_pr_lines:
            # Scale weight with how far over the limit we are (capped at 3x).
            overage = min(3, total_lines // max(1, thresholds.max_pr_lines))
            findings.append(
                Finding(
                    analyzer=self.name,
                    severity=Severity.WARN,
                    message=(
                        f"Large PR: {total_lines} lines changed "
                        f"(+{total_added}/-{total_removed}), over the "
                        f"{thresholds.max_pr_lines}-line guideline"
                    ),
                    weight=weight * overage,
                )
            )

        if file_count > thresholds.max_files:
            findings.append(
                Finding(
                    analyzer=self.name,
                    severity=Severity.WARN,
                    message=(
                        f"Wide PR: {file_count} files touched, over the "
                        f"{thresholds.max_files}-file guideline"
                    ),
                    weight=weight,
                )
            )
        return findings
