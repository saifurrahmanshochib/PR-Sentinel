"""Input sources for the analysis engine: diff text and file-content readers.

The engine is deliberately agnostic about *where* a diff and file contents come
from. In M1 the CLI supplies them from a git working tree or a diff file; in M2
the GitHub App will supply them from the API. Both paths build the same
:class:`AnalysisContext`.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

from pr_sentinel.analysis.base import FileReader


def diff_from_git(repo: str | Path, base: str | None = None) -> str:
    """Return unified-diff text for a git repo.

    With ``base`` (a ref/commit), diffs ``base...HEAD``. Without it, diffs the
    working tree (staged + unstaged) against HEAD — handy for a local pre-push
    check.
    """
    repo = Path(repo)
    if base:
        args = ["git", "-C", str(repo), "diff", "--unified=3", f"{base}...HEAD"]
    else:
        args = ["git", "-C", str(repo), "diff", "--unified=3", "HEAD"]
    result = subprocess.run(args, capture_output=True, text=True, check=True)
    return result.stdout


def repo_file_reader(repo: str | Path) -> FileReader:
    """A :data:`FileReader` that reads post-change content from the working tree."""
    root = Path(repo)

    def read(path: str) -> str | None:
        target = root / path
        try:
            return target.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            return None

    return read


def diff_from_file(path: str | Path) -> str:
    return Path(path).read_text(encoding="utf-8")
