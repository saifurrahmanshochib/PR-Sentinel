# Configuration

PR Sentinel reads an optional `.pr-sentinel.yml` from the repository root
(auto-discovered by walking up from the analyzed path). All keys are optional
and fall back to sensible defaults. A full annotated example lives at
[`.pr-sentinel.example.yml`](../.pr-sentinel.example.yml).

## Sections

### `thresholds`
- `max_complexity` (int, default `10`) — cyclomatic complexity above which a
  *touched* function is flagged.
- `max_pr_lines` (int, default `400`) — total added+removed lines before the
  churn analyzer flags the PR as large. Weight scales up to 3× with overage.
- `max_files` (int, default `40`) — files touched before a PR is flagged wide.
- `secret_entropy` (float, default `4.0`) — Shannon-entropy floor (bits/char)
  for the generic high-entropy secret heuristic.

### `weights`
Points each finding type contributes to the composite 0–100 score. Raise
`secrets` to make leaked credentials dominate; lower `churn` if your team
prefers large PRs.

### `checks`
Boolean toggles to enable/disable each analyzer by name (`complexity`,
`coverage`, `secrets`, `churn`, `debug_leftovers`).

### `ignore.paths`
Glob patterns (matched against the file path) excluded from all analysis —
generated code, migrations, vendored files, fixtures.

### `risk_bands`
`low_max` and `medium_max` set the inclusive upper bounds of the 🟢 and 🟡
bands. Anything above `medium_max` is 🔴. A committed secret always forces 🔴.
