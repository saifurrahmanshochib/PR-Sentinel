"""``pr-sentinel`` command-line interface (M1).

Analyze a diff and print a risk report to the terminal, as Markdown, or as
JSON. Designed to double as a local pre-push check and a CI gate (via
``--fail-on``), independent of the GitHub App layer.
"""

from __future__ import annotations

import sys
from enum import StrEnum
from pathlib import Path
from typing import Annotated, NoReturn

import typer
from rich.console import Console

from pr_sentinel.analysis.base import AnalysisContext, FileReader
from pr_sentinel.analysis.engine import run_analysis
from pr_sentinel.config import Config
from pr_sentinel.diffparse import parse_diff
from pr_sentinel.models import AnalysisResult, RiskLevel
from pr_sentinel.report import render_json, render_markdown, render_terminal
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
) -> None:
    """Analyze a diff and report its risk."""
    config = Config.load(config_path) if config_path else Config.discover(repo)

    diff_text, reader = _resolve_input(diff, repo)
    files = parse_diff(diff_text)

    ctx = AnalysisContext(files=files, config=config, read_new_file=reader)
    result = run_analysis(ctx)

    _emit(result, output_format)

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


def _emit(result: AnalysisResult, output_format: OutputFormat) -> None:
    if output_format is OutputFormat.terminal:
        render_terminal(result, console)
    elif output_format is OutputFormat.markdown:
        # Print raw — rich would soft-wrap and mangle the Markdown/JSON.
        print(render_markdown(result))
    else:
        print(render_json(result))


def _fail(message: str) -> NoReturn:
    err_console.print(f"[red]error:[/] {message}")
    raise typer.Exit(code=2)


if __name__ == "__main__":
    app()
