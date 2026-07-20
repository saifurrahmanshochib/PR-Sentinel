"""Shared context and the analyzer protocol."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from fnmatch import fnmatch
from typing import Protocol, runtime_checkable

from pr_sentinel.config import Config
from pr_sentinel.diffparse import DiffFile
from pr_sentinel.models import Finding

# Given a repo-relative path, return the file's post-change content, or None
# if it is unavailable (e.g. deleted, binary, or not fetched).
FileReader = Callable[[str], str | None]

# Inline markers that suppress findings on the line they appear on.
_SUPPRESSION_MARKERS = ("pr-sentinel: ignore", "noqa: pr-sentinel")


@dataclass
class AnalysisContext:
    """Everything an analyzer needs to inspect a change set."""

    files: list[DiffFile]
    config: Config
    read_new_file: FileReader

    def relevant_files(self) -> list[DiffFile]:
        """Files not excluded by the config's ignore globs."""
        patterns = self.config.ignore.paths
        return [f for f in self.files if not _is_ignored(f.path, patterns)]

    def suppressed_lines(self) -> set[tuple[str, int]]:
        """(path, new_lineno) pairs carrying an inline suppression marker."""
        suppressed: set[tuple[str, int]] = set()
        for file in self.files:
            for line in file.added_lines:
                if line.new_lineno is None:
                    continue
                if any(marker in line.content for marker in _SUPPRESSION_MARKERS):
                    suppressed.add((file.path, line.new_lineno))
        return suppressed


def _is_ignored(path: str, patterns: list[str]) -> bool:
    return any(fnmatch(path, pattern) for pattern in patterns)


@runtime_checkable
class Analyzer(Protocol):
    """A unit of analysis. Implementations must be side-effect free."""

    name: str

    def analyze(self, ctx: AnalysisContext) -> list[Finding]: ...
