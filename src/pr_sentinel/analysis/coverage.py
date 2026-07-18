"""Heuristic test-coverage gap detector.

We cannot measure real coverage from a diff alone, so this uses a pragmatic
signal: a source module changed without any matching test file also changing.
It maps ``pkg/foo.py`` to test files named ``test_foo`` / ``foo_test`` and, as
a fallback, to any changed file under a tests directory.
"""

from __future__ import annotations

from pathlib import PurePosixPath

from pr_sentinel.analysis.base import AnalysisContext
from pr_sentinel.diffparse import DiffFile
from pr_sentinel.models import Finding, Severity

_SOURCE_SUFFIXES = {".py"}


def _is_test_file(path: str) -> bool:
    p = PurePosixPath(path)
    parts = {part.lower() for part in p.parts}
    if {"tests", "test"} & parts:
        return True
    stem = p.stem.lower()
    return stem.startswith("test_") or stem.endswith("_test")


def _is_source_file(file: DiffFile) -> bool:
    if file.is_binary or file.is_deleted:
        return False
    return PurePosixPath(file.path).suffix in _SOURCE_SUFFIXES and not _is_test_file(file.path)


class CoverageHeuristic:
    name = "coverage"

    def analyze(self, ctx: AnalysisContext) -> list[Finding]:
        files = ctx.relevant_files()
        changed_test_stems = self._changed_test_stems(files)
        any_test_changed = any(_is_test_file(f.path) for f in files)

        findings: list[Finding] = []
        weight = ctx.config.weights.untested

        for file in files:
            if not _is_source_file(file):
                continue
            stem = PurePosixPath(file.path).stem
            # Covered if a same-named test changed, or (weak signal) any test did.
            if stem in changed_test_stems:
                continue
            severity = Severity.INFO if any_test_changed else Severity.WARN
            findings.append(
                Finding(
                    analyzer=self.name,
                    severity=severity,
                    message=(
                        f"Source changed without a matching test change "
                        f"(no test_{stem}/{stem}_test touched)"
                    ),
                    file=file.path,
                    weight=weight,
                )
            )
        return findings

    def _changed_test_stems(self, files: list[DiffFile]) -> set[str]:
        stems: set[str] = set()
        for file in files:
            if not _is_test_file(file.path):
                continue
            stem = PurePosixPath(file.path).stem.lower()
            for prefix in ("test_",):
                if stem.startswith(prefix):
                    stems.add(stem[len(prefix) :])
            if stem.endswith("_test"):
                stems.add(stem[: -len("_test")])
        return stems
