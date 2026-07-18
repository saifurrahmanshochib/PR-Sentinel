from __future__ import annotations

from pr_sentinel.analysis.complexity import ComplexityAnalyzer
from tests.conftest import make_context


def _branchy_function(branches: int) -> str:
    lines = ["def classify(x):"]
    lines.append("    if x == 0:")
    lines.append("        return 0")
    for i in range(1, branches):
        lines.append(f"    elif x == {i}:")
        lines.append(f"        return {i}")
    lines.append("    return -1")
    return "\n".join(lines) + "\n"


def _new_file_diff(path: str, source: str) -> str:
    n = source.count("\n")
    body = "".join(f"+{line}\n" for line in source.splitlines())
    return (
        f"diff --git a/{path} b/{path}\n"
        "new file mode 100644\n"
        "--- /dev/null\n"
        f"+++ b/{path}\n"
        f"@@ -0,0 +1,{n} @@\n" + body
    )


def test_complex_function_flagged():
    source = _branchy_function(14)  # complexity well above the default 10
    diff = _new_file_diff("app/logic.py", source)
    ctx = make_context(diff, files={"app/logic.py": source})
    findings = ComplexityAnalyzer().analyze(ctx)
    assert len(findings) == 1
    assert findings[0].file == "app/logic.py"
    assert "cyclomatic complexity" in findings[0].message


def test_simple_function_not_flagged():
    source = _branchy_function(3)  # complexity ~4
    diff = _new_file_diff("app/logic.py", source)
    ctx = make_context(diff, files={"app/logic.py": source})
    assert ComplexityAnalyzer().analyze(ctx) == []


def test_missing_file_content_skipped():
    source = _branchy_function(14)
    diff = _new_file_diff("app/logic.py", source)
    # No file content provided -> reader returns None -> analyzer skips.
    ctx = make_context(diff, files={})
    assert ComplexityAnalyzer().analyze(ctx) == []


def test_non_python_file_skipped():
    diff = _new_file_diff("README.md", "# hello\n")
    ctx = make_context(diff, files={"README.md": "# hello\n"})
    assert ComplexityAnalyzer().analyze(ctx) == []


def test_untouched_complex_function_not_flagged():
    source = _branchy_function(14)
    # A diff that only touches an unrelated line far below the function.
    diff = (
        "diff --git a/app/logic.py b/app/logic.py\n"
        "--- a/app/logic.py\n"
        "+++ b/app/logic.py\n"
        "@@ -100,0 +101,1 @@\n"
        "+UNRELATED = 1\n"
    )
    ctx = make_context(diff, files={"app/logic.py": source})
    assert ComplexityAnalyzer().analyze(ctx) == []
