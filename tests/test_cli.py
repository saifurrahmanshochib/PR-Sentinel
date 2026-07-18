from __future__ import annotations

import json
from pathlib import Path

from typer.testing import CliRunner

from pr_sentinel.cli import app

runner = CliRunner()
FIXTURE = Path(__file__).parent / "fixtures" / "sample.diff"


def test_analyze_terminal_output():
    result = runner.invoke(app, ["analyze", "--diff", str(FIXTURE)])
    assert result.exit_code == 0
    assert "RISK" in result.stdout


def test_analyze_json_output():
    result = runner.invoke(app, ["analyze", "--diff", str(FIXTURE), "--format", "json"])
    assert result.exit_code == 0
    payload = json.loads(result.stdout)
    assert payload["risk_level"] == "high"


def test_analyze_markdown_output():
    result = runner.invoke(app, ["analyze", "--diff", str(FIXTURE), "--format", "markdown"])
    assert result.exit_code == 0
    assert "PR Sentinel" in result.stdout


def test_fail_on_high_exits_nonzero():
    result = runner.invoke(
        app, ["analyze", "--diff", str(FIXTURE), "--fail-on", "high", "--format", "json"]
    )
    assert result.exit_code == 1


def test_missing_diff_file_errors():
    result = runner.invoke(app, ["analyze", "--diff", "does-not-exist.diff"])
    assert result.exit_code == 2


def test_stdin_diff(tmp_path):
    result = runner.invoke(app, ["analyze", "--diff", "-"], input=FIXTURE.read_text())
    assert result.exit_code == 0
