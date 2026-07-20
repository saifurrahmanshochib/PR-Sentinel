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


def test_analyze_html_output():
    result = runner.invoke(app, ["analyze", "--diff", str(FIXTURE), "--format", "html"])
    assert result.exit_code == 0
    assert "<!doctype html>" in result.stdout


def test_analyze_records_metrics_then_metrics_command(tmp_path):
    db = tmp_path / "metrics.db"
    rec = runner.invoke(
        app,
        [
            "analyze",
            "--diff",
            str(FIXTURE),
            "--format",
            "json",
            "--metrics-db",
            str(db),
            "--repo-name",
            "octo/demo",
            "--pr",
            "7",
        ],
    )
    assert rec.exit_code == 0
    assert db.is_file()

    out = runner.invoke(app, ["metrics", "--db", str(db)])
    assert out.exit_code == 0
    assert "octo/demo" in out.stdout
    assert "1 runs" in out.stdout


def test_metrics_missing_db_errors():
    result = runner.invoke(app, ["metrics", "--db", "nope.db"])
    assert result.exit_code == 2
