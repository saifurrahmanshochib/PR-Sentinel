"""``pr-sentinel`` command-line interface.

Analyze a diff and print a risk report (terminal / Markdown / JSON / HTML).
Designed to double as a local pre-push check and a CI gate (via ``--fail-on``),
independent of the GitHub App layer. Also exposes ``metrics`` to inspect the
historical PR-quality store.
"""

from __future__ import annotations

import sys
import time
from enum import StrEnum
from pathlib import Path
from typing import Annotated, NoReturn

import typer
from rich.console import Console
from rich.table import Table

from pr_sentinel.analysis.base import AnalysisContext, FileReader
from pr_sentinel.analysis.engine import run_analysis
from pr_sentinel.config import Config
from pr_sentinel.diffparse import parse_diff
from pr_sentinel.metrics import MetricsStore
from pr_sentinel.models import AnalysisResult, RiskLevel
from pr_sentinel.report import render_html, render_json, render_markdown, render_terminal
from pr_sentinel.sources import diff_from_file, diff_from_git, repo_file_reader

app = typer.Typer(
    name="pr-sentinel",
    help="Automated pull-request risk reviewer.",
    add_completion=False,
    no_args_is_help=True,
)
console = Console()
err_console = Console(stderr=True)


class OutputFormat(StrEnum):
    terminal = "terminal"
    markdown = "markdown"
    json = "json"
    html = "html"


# Ordered least→most risky so `--fail-on` comparisons are simple.
_LEVEL_ORDER = {RiskLevel.LOW: 0, RiskLevel.MEDIUM: 1, RiskLevel.HIGH: 2}


@app.callback()
def _main() -> None:
    """PR Sentinel — automated pull-request risk reviewer."""


@app.command()
def analyze(
    diff: Annotated[
        Path | None,
        typer.Option("--diff", help="Path to a unified-diff file. Use '-' for stdin."),
    ] = None,
    repo: Annotated[
        Path,
        typer.Option("--repo", help="Repository root (for git diffs and reading files)."),
    ] = Path("."),
    base: Annotated[
        str | None,
        typer.Option("--base", help="Base ref to diff against (default: working tree vs HEAD)."),
    ] = None,
    config_path: Annotated[
        Path | None,
        typer.Option("--config", help="Path to .pr-sentinel.yml (default: auto-discover)."),
    ] = None,
    output_format: Annotated[
        OutputFormat,
        typer.Option("--format", "-f", help="Output format."),
    ] = OutputFormat.terminal,
    fail_on: Annotated[
        RiskLevel | None,
        typer.Option("--fail-on", help="Exit non-zero at or above this risk level (for CI)."),
    ] = None,
    metrics_db: Annotated[
        Path | None,
        typer.Option("--metrics-db", help="SQLite file to record this run into (optional)."),
    ] = None,
    repo_name: Annotated[
        str,
        typer.Option("--repo-name", help="Repo label stored with metrics."),
    ] = "local",
    pr_number: Annotated[
        int,
        typer.Option("--pr", help="PR number stored with metrics."),
    ] = 0,
) -> None:
    """Analyze a diff and report its risk."""
    config = Config.load(config_path) if config_path else Config.discover(repo)

    diff_text, reader = _resolve_input(diff, repo)
    files = parse_diff(diff_text)

    ctx = AnalysisContext(files=files, config=config, read_new_file=reader)
    result = run_analysis(ctx)

    _emit(result, output_format)

    if metrics_db is not None:
        with MetricsStore(metrics_db) as store:
            store.record(repo_name, pr_number, result, int(time.time()))

    if fail_on is not None and _LEVEL_ORDER[result.risk_level] >= _LEVEL_ORDER[fail_on]:
        err_console.print(
            f"[red]FAIL[/]: risk level '{result.risk_level.value}' "
            f"meets/exceeds --fail-on '{fail_on.value}'"
        )
        raise typer.Exit(code=1)


def _resolve_input(diff: Path | None, repo: Path) -> tuple[str, FileReader]:
    """Return (diff_text, file_reader) for the chosen input source."""
    reader = repo_file_reader(repo)
    if diff is None:
        try:
            return diff_from_git(repo), reader
        except FileNotFoundError as exc:  # git not installed
            _fail(f"git executable not found: {exc}")
        except Exception as exc:
            _fail(f"failed to run git diff in {repo}: {exc}")
    if str(diff) == "-":
        return sys.stdin.read(), reader
    if not diff.is_file():
        _fail(f"diff file not found: {diff}")
    return diff_from_file(diff), reader


@app.command()
def metrics(
    db: Annotated[Path, typer.Option("--db", help="Path to the metrics SQLite file.")],
    repo_name: Annotated[
        str | None,
        typer.Option("--repo-name", help="Filter to a single repo label."),
    ] = None,
    limit: Annotated[int, typer.Option("--limit", help="Recent runs to show.")] = 10,
) -> None:
    """Show historical PR-quality metrics from a store."""
    if not db.is_file():
        _fail(f"metrics db not found: {db}")
    with MetricsStore(db) as store:
        summary = store.summary(repo_name, limit)

    if summary.runs == 0:
        console.print("[dim]No runs recorded yet.[/]")
        return

    console.print(
        f"[bold]{summary.runs}[/] runs · avg risk [bold]{summary.avg_risk_score}[/] · "
        + " ".join(f"{lvl}={n}" for lvl, n in sorted(summary.level_counts.items()))
    )
    if summary.findings_by_analyzer:
        console.print(
            "[dim]findings by analyzer:[/] "
            + ", ".join(f"{a}={n}" for a, n in summary.findings_by_analyzer.items())
        )

    table = Table(title="Recent runs")
    table.add_column("When (epoch)", style="dim")
    table.add_column("Repo", style="cyan")
    table.add_column("PR")
    table.add_column("Risk")
    table.add_column("Score", justify="right")
    table.add_column("Findings", justify="right")
    for run in summary.recent:
        table.add_row(
            str(run.ts),
            run.repo,
            str(run.pr_number),
            run.risk_level,
            str(run.risk_score),
            str(run.findings_total),
        )
    console.print(table)


def _emit(result: AnalysisResult, output_format: OutputFormat) -> None:
    if output_format is OutputFormat.terminal:
        render_terminal(result, console)
    elif output_format is OutputFormat.markdown:
        # Print raw — rich would soft-wrap and mangle the Markdown/JSON/HTML.
        print(render_markdown(result))
    elif output_format is OutputFormat.html:
        print(render_html(result))
    else:
        print(render_json(result))


def _fail(message: str) -> NoReturn:
    err_console.print(f"[red]error:[/] {message}")
    raise typer.Exit(code=2)


if __name__ == "__main__":
    app()
