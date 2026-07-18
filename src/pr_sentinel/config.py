"""Configuration model and loader for a per-repository ``.pr-sentinel.yml``."""

from __future__ import annotations

from pathlib import Path

import yaml
from pydantic import BaseModel, Field


class Thresholds(BaseModel):
    max_complexity: int = 10
    max_pr_lines: int = 400
    max_files: int = 40
    # Shannon-entropy floor (bits/char) for a token to look secret-like.
    secret_entropy: float = 4.0


class Weights(BaseModel):
    complexity: int = 4
    untested: int = 6
    secrets: int = 50
    churn: int = 3
    debug_leftovers: int = 2


class Checks(BaseModel):
    complexity: bool = True
    coverage: bool = True
    secrets: bool = True
    churn: bool = True
    debug_leftovers: bool = True


class IgnoreRules(BaseModel):
    # Glob patterns (matched against the file path) excluded from analysis.
    paths: list[str] = Field(default_factory=lambda: ["**/migrations/**", "**/tests/fixtures/**"])


class RiskBands(BaseModel):
    """Upper bound (inclusive) of the low and medium bands; above = high."""

    low_max: int = 20
    medium_max: int = 60


class Config(BaseModel):
    thresholds: Thresholds = Field(default_factory=Thresholds)
    weights: Weights = Field(default_factory=Weights)
    checks: Checks = Field(default_factory=Checks)
    ignore: IgnoreRules = Field(default_factory=IgnoreRules)
    risk_bands: RiskBands = Field(default_factory=RiskBands)

    @classmethod
    def load(cls, path: str | Path | None) -> Config:
        """Load config from ``path``; return defaults if it is missing/empty."""
        if path is None:
            return cls()
        p = Path(path)
        if not p.is_file():
            return cls()
        data = yaml.safe_load(p.read_text()) or {}
        return cls.model_validate(data)

    @classmethod
    def discover(cls, start: str | Path = ".") -> Config:
        """Walk up from ``start`` looking for a ``.pr-sentinel.yml``."""
        current = Path(start).resolve()
        for directory in (current, *current.parents):
            candidate = directory / ".pr-sentinel.yml"
            if candidate.is_file():
                return cls.load(candidate)
        return cls()
