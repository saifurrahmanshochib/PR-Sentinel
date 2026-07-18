"""A small, dependency-free unified-diff parser.

Parses ``git diff`` / unified-diff text into structured :class:`DiffFile`
objects with per-line new/old line numbers. Kept deliberately self-contained
(no ``unidiff`` dependency) both to avoid a runtime dependency and because the
parsing logic is a good demonstration of the engine's core mechanics.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Literal

LineKind = Literal["add", "del", "context"]

_HUNK_RE = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")
_DIFF_GIT_RE = re.compile(r"^diff --git a/(.+?) b/(.+)$")


@dataclass
class DiffLine:
    """One line inside a hunk."""

    content: str
    kind: LineKind
    old_lineno: int | None = None
    new_lineno: int | None = None


@dataclass
class DiffFile:
    """All changes to a single file."""

    old_path: str
    new_path: str
    is_new: bool = False
    is_deleted: bool = False
    is_binary: bool = False
    lines: list[DiffLine] = field(default_factory=list)

    @property
    def path(self) -> str:
        """The path to report on — the new path unless the file was deleted."""
        return self.old_path if self.is_deleted else self.new_path

    @property
    def added_lines(self) -> list[DiffLine]:
        return [ln for ln in self.lines if ln.kind == "add"]

    @property
    def removed_lines(self) -> list[DiffLine]:
        return [ln for ln in self.lines if ln.kind == "del"]

    @property
    def added_count(self) -> int:
        return len(self.added_lines)

    @property
    def removed_count(self) -> int:
        return len(self.removed_lines)


def parse_diff(text: str) -> list[DiffFile]:
    """Parse unified-diff text into a list of :class:`DiffFile`."""

    files: list[DiffFile] = []
    current: DiffFile | None = None
    old_lineno = 0
    new_lineno = 0

    for raw in text.splitlines():
        git_match = _DIFF_GIT_RE.match(raw)
        if git_match:
            current = DiffFile(old_path=git_match.group(1), new_path=git_match.group(2))
            files.append(current)
            continue

        if current is None:
            continue

        if raw.startswith("Binary files") or raw.startswith("GIT binary patch"):
            current.is_binary = True
            continue

        if raw.startswith("new file mode"):
            current.is_new = True
            continue
        if raw.startswith("deleted file mode"):
            current.is_deleted = True
            continue

        # Path headers. Fall back to these when there is no `diff --git` line
        # (e.g. a plain `diff -u` between two files).
        if raw.startswith("--- "):
            current.old_path = _strip_path(raw[4:])
            continue
        if raw.startswith("+++ "):
            current.new_path = _strip_path(raw[4:])
            continue

        hunk = _HUNK_RE.match(raw)
        if hunk:
            old_lineno = int(hunk.group(1))
            new_lineno = int(hunk.group(3))
            continue

        if not raw:
            # Blank line inside a context region.
            current.lines.append(
                DiffLine(content="", kind="context", old_lineno=old_lineno, new_lineno=new_lineno)
            )
            old_lineno += 1
            new_lineno += 1
            continue

        marker, body = raw[0], raw[1:]
        if marker == "+":
            current.lines.append(DiffLine(content=body, kind="add", new_lineno=new_lineno))
            new_lineno += 1
        elif marker == "-":
            current.lines.append(DiffLine(content=body, kind="del", old_lineno=old_lineno))
            old_lineno += 1
        elif marker == " ":
            current.lines.append(
                DiffLine(content=body, kind="context", old_lineno=old_lineno, new_lineno=new_lineno)
            )
            old_lineno += 1
            new_lineno += 1
        # Any other marker (e.g. "\ No newline at end of file") is ignored.

    return files


def _strip_path(path: str) -> str:
    """Normalise a diff path header: drop the a//b/ prefix and tab timestamps."""
    path = path.split("\t", 1)[0].strip()
    if path in {"/dev/null", ""}:
        return path
    for prefix in ("a/", "b/"):
        if path.startswith(prefix):
            return path[len(prefix) :]
    return path
