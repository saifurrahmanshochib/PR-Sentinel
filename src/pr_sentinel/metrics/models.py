"""Output models for metrics queries."""

from __future__ import annotations

from pydantic import BaseModel, Field


class RunRecord(BaseModel):
    """A single persisted analysis run."""

    id: int
    ts: int
    repo: str
    pr_number: int
    risk_score: int
    risk_level: str
    files_changed: int
    lines_added: int
    lines_removed: int
    findings_total: int


class MetricsSummary(BaseModel):
    """Aggregate view over a set of runs."""

    runs: int = 0
    avg_risk_score: float = 0.0
    level_counts: dict[str, int] = Field(default_factory=dict)
    findings_by_analyzer: dict[str, int] = Field(default_factory=dict)
    recent: list[RunRecord] = Field(default_factory=list)
