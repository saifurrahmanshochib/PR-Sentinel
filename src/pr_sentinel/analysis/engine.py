"""Orchestrates the enabled analyzers over a change set."""

from __future__ import annotations

from pr_sentinel.analysis.base import AnalysisContext, Analyzer
from pr_sentinel.analysis.churn import ChurnAnalyzer
from pr_sentinel.analysis.complexity import ComplexityAnalyzer
from pr_sentinel.analysis.coverage import CoverageHeuristic
from pr_sentinel.analysis.debug_leftovers import DebugLeftoverScanner
from pr_sentinel.analysis.secrets import SecretScanner
from pr_sentinel.models import AnalysisResult, Finding
from pr_sentinel.scoring import compute_level, compute_score

# Registered by name so config `checks` toggles can enable/disable each.
DEFAULT_ANALYZERS: dict[str, Analyzer] = {
    "complexity": ComplexityAnalyzer(),
    "coverage": CoverageHeuristic(),
    "secrets": SecretScanner(),
    "churn": ChurnAnalyzer(),
    "debug_leftovers": DebugLeftoverScanner(),
}


def run_analysis(
    ctx: AnalysisContext,
    analyzers: dict[str, Analyzer] | None = None,
) -> AnalysisResult:
    """Run all enabled analyzers and assemble a scored result."""
    registry = analyzers if analyzers is not None else DEFAULT_ANALYZERS
    checks = ctx.config.checks.model_dump()

    findings: list[Finding] = []
    for name, analyzer in registry.items():
        if not checks.get(name, True):
            continue
        findings.extend(analyzer.analyze(ctx))

    findings = _apply_filters(findings, ctx)

    # Stable, useful ordering: most severe first, then by score contribution.
    findings.sort(key=lambda f: (f.severity, f.weight), reverse=True)

    score = compute_score(findings, ctx.config)
    level = compute_level(score, findings, ctx.config)

    files = ctx.relevant_files()
    stats = {
        "files_changed": len(files),
        "lines_added": sum(f.added_count for f in files),
        "lines_removed": sum(f.removed_count for f in files),
        "findings": len(findings),
    }

    return AnalysisResult(findings=findings, risk_score=score, risk_level=level, stats=stats)


def _apply_filters(findings: list[Finding], ctx: AnalysisContext) -> list[Finding]:
    """Drop inline-suppressed and below-min-severity findings."""
    min_severity = ctx.config.min_severity
    suppressed = ctx.suppressed_lines() if ctx.config.honor_suppressions else set()

    kept: list[Finding] = []
    for finding in findings:
        if finding.severity < min_severity:
            continue
        if finding.line is not None and (finding.file or "", finding.line) in suppressed:
            continue
        kept.append(finding)
    return kept
