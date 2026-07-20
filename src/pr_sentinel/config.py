"""Configuration model and loader for a per-repository ``.pr-sentinel.yml``."""

from __future__ import annotations

from fnmatch import fnmatch
from pathlib import Path

import yaml
from pydantic import BaseModel, Field, field_validator

from pr_sentinel.models import Severity


def _deep_merge(base: dict[str, object], overlay: dict[str, object]) -> dict[str, object]:
    """Recursively merge ``overlay`` into ``base`` (overlay wins); returns a new dict."""
    result = dict(base)
    for key, value in overlay.items():
        existing = result.get(key)
        if isinstance(existing, dict) and isinstance(value, dict):
            result[key] = _deep_merge(existing, value)
        else:
            result[key] = value
    return result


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


class Override(BaseModel):
    """Per-path overrides for thresholds and weights.

    Any file whose path matches one of ``paths`` (glob) has the listed
    ``thresholds`` / ``weights`` keys overlaid on the base config. Later matching
    overrides win, so order from general to specific.
    """

    paths: list[str] = Field(default_factory=list)
    thresholds: dict[str, float] = Field(default_factory=dict)
    weights: dict[str, int] = Field(default_factory=dict)

    def matches(self, path: str) -> bool:
        return any(fnmatch(path, pattern) for pattern in self.paths)


class Config(BaseModel):
    thresholds: Thresholds = Field(default_factory=Thresholds)
    weights: Weights = Field(default_factory=Weights)
    checks: Checks = Field(default_factory=Checks)
    ignore: IgnoreRules = Field(default_factory=IgnoreRules)
    risk_bands: RiskBands = Field(default_factory=RiskBands)
    overrides: list[Override] = Field(default_factory=list)

    # Only report findings at or above this severity ("info"|"warning"|"critical").
    min_severity: Severity = Severity.INFO
    # Honor inline "pr-sentinel: ignore" (and "noqa: pr-sentinel") line markers.
    honor_suppressions: bool = True
    # Extra user-supplied regexes for the secret scanner (matched on added lines).
    custom_secret_patterns: list[str] = Field(default_factory=list)

    @field_validator("min_severity", mode="before")
    @classmethod
    def _parse_min_severity(cls, value: object) -> Severity:
        if isinstance(value, str | int):
            return Severity.from_label(value)
        return value  # type: ignore[return-value]

    def thresholds_for(self, path: str) -> Thresholds:
        """Effective thresholds for ``path`` after applying matching overrides."""
        data = self.thresholds.model_dump()
        for override in self.overrides:
            if override.matches(path):
                data.update(override.thresholds)
        return Thresholds.model_validate(data)

    def weights_for(self, path: str) -> Weights:
        """Effective weights for ``path`` after applying matching overrides."""
        data = self.weights.model_dump()
        for override in self.overrides:
            if override.matches(path):
                data.update(override.weights)
        return Weights.model_validate(data)

    @classmethod
    def from_layers(cls, layers: list[dict[str, object] | None]) -> Config:
        """Build a Config by deep-merging config dicts, later layers winning.

        Used for org rollout: built-in defaults < org-wide default < repo config.
        Nested mappings merge recursively; scalars and lists are replaced by the
        later layer (a repo restates a list to change it, rather than appending).
        """
        merged: dict[str, object] = {}
        for layer in layers:
            if layer:
                merged = _deep_merge(merged, layer)
        return cls.model_validate(merged)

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
