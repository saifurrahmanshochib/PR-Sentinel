"""SQLite-backed store for historical analysis runs.

Zero external dependencies (stdlib ``sqlite3``). Each :meth:`record` call
persists one analysis run plus its per-analyzer finding counts, enabling trend
queries such as "average risk score for this repo" or "which analyzer fires
most often". Suitable for a local file or a shared volume in the M2 server.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path
from types import TracebackType

from pr_sentinel.metrics.models import MetricsSummary, RunRecord
from pr_sentinel.models import AnalysisResult, Severity

_SCHEMA = """
CREATE TABLE IF NOT EXISTS runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts INTEGER NOT NULL,
    repo TEXT NOT NULL,
    pr_number INTEGER NOT NULL,
    risk_score INTEGER NOT NULL,
    risk_level TEXT NOT NULL,
    files_changed INTEGER NOT NULL,
    lines_added INTEGER NOT NULL,
    lines_removed INTEGER NOT NULL,
    findings_total INTEGER NOT NULL,
    critical INTEGER NOT NULL,
    warning INTEGER NOT NULL,
    info INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS analyzer_counts (
    run_id INTEGER NOT NULL REFERENCES runs(id) ON DELETE CASCADE,
    analyzer TEXT NOT NULL,
    count INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_runs_repo ON runs(repo);
"""


class MetricsStore:
    def __init__(self, path: str | Path) -> None:
        self._conn = sqlite3.connect(str(path))
        self._conn.row_factory = sqlite3.Row
        self._conn.executescript(_SCHEMA)
        self._conn.commit()

    def __enter__(self) -> MetricsStore:
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        self.close()

    def close(self) -> None:
        self._conn.close()

    def record(self, repo: str, pr_number: int, result: AnalysisResult, at: int) -> int:
        """Persist one run; returns the new run id."""
        counts = result.counts_by_severity()
        stats = result.stats
        cur = self._conn.execute(
            """
            INSERT INTO runs (
                ts, repo, pr_number, risk_score, risk_level,
                files_changed, lines_added, lines_removed,
                findings_total, critical, warning, info
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                at,
                repo,
                pr_number,
                result.risk_score,
                result.risk_level.value,
                stats.get("files_changed", 0),
                stats.get("lines_added", 0),
                stats.get("lines_removed", 0),
                len(result.findings),
                counts[Severity.CRITICAL],
                counts[Severity.WARN],
                counts[Severity.INFO],
            ),
        )
        run_id = int(cur.lastrowid or 0)

        per_analyzer: dict[str, int] = {}
        for finding in result.findings:
            per_analyzer[finding.analyzer] = per_analyzer.get(finding.analyzer, 0) + 1
        self._conn.executemany(
            "INSERT INTO analyzer_counts (run_id, analyzer, count) VALUES (?, ?, ?)",
            [(run_id, name, count) for name, count in per_analyzer.items()],
        )
        self._conn.commit()
        return run_id

    def summary(self, repo: str | None = None, limit: int = 20) -> MetricsSummary:
        where, params = ("WHERE repo = ?", (repo,)) if repo else ("", ())

        agg = self._conn.execute(
            f"SELECT COUNT(*) AS n, COALESCE(AVG(risk_score), 0) AS avg FROM runs {where}",
            params,
        ).fetchone()
        if agg["n"] == 0:
            return MetricsSummary()

        levels = self._conn.execute(
            f"SELECT risk_level, COUNT(*) AS n FROM runs {where} GROUP BY risk_level",
            params,
        ).fetchall()

        analyzers = self._conn.execute(
            f"""
            SELECT ac.analyzer AS analyzer, SUM(ac.count) AS total
            FROM analyzer_counts ac JOIN runs r ON r.id = ac.run_id
            {where.replace("repo", "r.repo")}
            GROUP BY ac.analyzer ORDER BY total DESC
            """,
            params,
        ).fetchall()

        return MetricsSummary(
            runs=agg["n"],
            avg_risk_score=round(float(agg["avg"]), 1),
            level_counts={row["risk_level"]: row["n"] for row in levels},
            findings_by_analyzer={row["analyzer"]: int(row["total"]) for row in analyzers},
            recent=self.recent(repo, limit),
        )

    def recent(self, repo: str | None = None, limit: int = 20) -> list[RunRecord]:
        where, params = ("WHERE repo = ?", (repo,)) if repo else ("", ())
        rows = self._conn.execute(
            f"""
            SELECT id, ts, repo, pr_number, risk_score, risk_level,
                   files_changed, lines_added, lines_removed, findings_total
            FROM runs {where} ORDER BY ts DESC, id DESC LIMIT ?
            """,
            (*params, limit),
        ).fetchall()
        return [RunRecord.model_validate(dict(row)) for row in rows]
