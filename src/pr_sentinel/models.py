"""Core domain models shared across the analysis engine."""

from __future__ import annotations

from enum import IntEnum, StrEnum

from pydantic import BaseModel, Field


class Severity(IntEnum):
    """Relative importance of a finding. Higher wins when sorting."""

    INFO = 1
    WARN = 2
    CRITICAL = 3

    @property
    def label(self) -> str:
        return {1: "info", 2: "warning", 3: "critical"}[self.value]

    @classmethod
    def from_label(cls, value: str | int | Severity) -> Severity:
        """Parse a severity from an int or a label ("info"/"warning"/"critical")."""
        if isinstance(value, Severity):
            return value
        if isinstance(value, int):
            return cls(value)
        labels = {"info": cls.INFO, "warn": cls.WARN, "warning": cls.WARN, "critical": cls.CRITICAL}
        try:
            return labels[value.strip().lower()]
        except KeyError as exc:
            raise ValueError(f"unknown severity: {value!r}") from exc


class RiskLevel(StrEnum):
    """Bucketed risk band derived from the composite score."""

    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"

    @property
    def emoji(self) -> str:
        return {"low": "🟢", "medium": "🟡", "high": "🔴"}[self.value]


class Finding(BaseModel):
    """A single issue surfaced by an analyzer."""

    analyzer: str
    severity: Severity
    message: str
    file: str | None = None
    line: int | None = None
    # Points this finding contributes to the composite risk score.
    weight: int = 0

    def location(self) -> str:
        if self.file and self.line:
            return f"{self.file}:{self.line}"
        return self.file or "(repository)"


class AnalysisResult(BaseModel):
    """The full output of an analysis run."""

    findings: list[Finding] = Field(default_factory=list)
    risk_score: int = 0
    risk_level: RiskLevel = RiskLevel.LOW
    stats: dict[str, int] = Field(default_factory=dict)

    def findings_by_file(self) -> dict[str, list[Finding]]:
        grouped: dict[str, list[Finding]] = {}
        for finding in self.findings:
            grouped.setdefault(finding.file or "(repository)", []).append(finding)
        return grouped

    def counts_by_severity(self) -> dict[Severity, int]:
        counts: dict[Severity, int] = dict.fromkeys(Severity, 0)
        for finding in self.findings:
            counts[finding.severity] += 1
        return counts
