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


def _is_ignored(path: str, patterns: list[str]) -> bool:
    return any(fnmatch(path, pattern) for pattern in patterns)


@runtime_checkable
class Analyzer(Protocol):
    """A unit of analysis. Implementations must be side-effect free."""

    name: str

    def analyze(self, ctx: AnalysisContext) -> list[Finding]: ...
