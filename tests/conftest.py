"""Shared test fixtures and builders."""

from __future__ import annotations

from collections.abc import Mapping

import pytest

from pr_sentinel.analysis.base import AnalysisContext
from pr_sentinel.config import Config
from pr_sentinel.diffparse import parse_diff


def make_context(
    diff_text: str, files: Mapping[str, str] | None = None, config: Config | None = None
) -> AnalysisContext:
    """Build an AnalysisContext from diff text and optional new-file contents."""
    contents = dict(files or {})
    return AnalysisContext(
        files=parse_diff(diff_text),
        config=config or Config(),
        read_new_file=lambda path: contents.get(path),
    )


@pytest.fixture
def build_context():
    return make_context


@pytest.fixture
def config() -> Config:
    return Config()
