from __future__ import annotations

from pathlib import Path

from pr_sentinel.diffparse import parse_diff

FIXTURE = Path(__file__).parent / "fixtures" / "sample.diff"


def test_parses_multiple_files():
    files = parse_diff(FIXTURE.read_text())
    assert [f.path for f in files] == ["app/service.py", "app/new_module.py"]


def test_new_file_flagged():
    files = parse_diff(FIXTURE.read_text())
    new_module = files[1]
    assert new_module.is_new is True
    assert new_module.added_count == 2
    assert new_module.removed_count == 0


def test_added_line_numbers_are_tracked():
    files = parse_diff(FIXTURE.read_text())
    service = files[0]
    # The added function body starts on new line 4 (after the two context lines
    # and a blank added line).
    added_contents = [ln.content for ln in service.added_lines]
    assert any("def added_function" in c for c in added_contents)
    for line in service.added_lines:
        assert line.new_lineno is not None


def test_strips_a_b_prefixes_from_path_headers():
    diff = "diff --git a/foo.py b/foo.py\n--- a/foo.py\n+++ b/foo.py\n@@ -1 +1,2 @@\n old\n+new\n"
    files = parse_diff(diff)
    assert files[0].old_path == "foo.py"
    assert files[0].new_path == "foo.py"


def test_binary_file_detected():
    diff = (
        "diff --git a/logo.png b/logo.png\n"
        "index 111..222 100644\n"
        "Binary files a/logo.png and b/logo.png differ\n"
    )
    files = parse_diff(diff)
    assert files[0].is_binary is True
