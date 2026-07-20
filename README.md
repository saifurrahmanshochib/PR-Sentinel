# PR Sentinel 🛡️

**Automated pull-request risk reviewer.** PR Sentinel analyzes a diff and posts
a single, actionable risk assessment — complexity hotspots, missing test
coverage, committed secrets, oversized changes, and debugging leftovers — so
reviewers focus on what matters.

[![CI](https://github.com/your-org/pr-sentinel/actions/workflows/ci.yml/badge.svg)](https://github.com/your-org/pr-sentinel/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.11%2B-blue)
![License](https://img.shields.io/badge/license-MIT-green)

> **Status:** M1 (analysis engine + CLI) and M2 (GitHub App / webhook server)
> are complete. Run the CLI locally, or deploy the webhook server to post
> automated risk comments on real PRs.

---

## What it checks

| Analyzer | What it flags |
|---|---|
| **complexity** | Functions whose cyclomatic complexity exceeds a threshold *and* were touched by the diff (via [`radon`](https://radon.readthedocs.io)) |
| **coverage** | Source files changed without a matching test change (heuristic) |
| **secrets** | Provider token patterns (AWS, GitHub, Slack, Stripe, GCP, JWT, private keys) plus a Shannon-entropy fallback |
| **churn** | Oversized PRs by line count and file spread |
| **debug_leftovers** | `breakpoint()`, `pdb`, stray `print()` / `console.log`, `TODO`/`FIXME` |

Findings roll up into a transparent **0–100 risk score** and a 🟢/🟡/🔴 band.
Any committed secret forces 🔴 regardless of score.

## Install

```bash
pip install -e ".[dev]"      # from a clone
```

## Usage

```bash
# Analyze the working tree against HEAD (run inside a git repo)
pr-sentinel analyze

# Analyze against a base branch
pr-sentinel analyze --base origin/main

# Analyze a saved diff file (or pipe one in)
pr-sentinel analyze --diff changes.diff
git diff origin/main | pr-sentinel analyze --diff -

# Machine-readable / shareable output
pr-sentinel analyze --format json
pr-sentinel analyze --format markdown    # the exact GitHub-comment body
pr-sentinel analyze --format html > report.html   # self-contained page

# Record runs and inspect PR-quality trends over time
pr-sentinel analyze --metrics-db metrics.db --repo-name me/proj --pr 42
pr-sentinel metrics --db metrics.db

# CI gate: exit non-zero at or above a risk level
pr-sentinel analyze --base origin/main --fail-on high
```

### As a GitHub App (webhook server)

```bash
pip install -e ".[server]"
# Configure GITHUB_APP_ID / GITHUB_WEBHOOK_SECRET / GITHUB_PRIVATE_KEY(_PATH)
uvicorn pr_sentinel.server.main:app --port 8000        # or: docker compose up --build
```

The server verifies each webhook's HMAC signature, fetches the PR diff and
changed-file contents, runs the same M1 engine, and upserts a single sticky
comment. See [docs/self-hosting.md](docs/self-hosting.md).

### Deploy

The server is a stateless container listening on `$PORT` with a `/healthz`
check. One-click-ish paths:

- **Render** — New → Blueprint → this repo (reads [`render.yaml`](render.yaml))
- **Fly.io** — `fly launch --no-deploy && fly secrets set … && fly deploy` ([`fly.toml`](fly.toml))
- **Any Docker host** — `docker build -t pr-sentinel . && docker run -p 8000:8000 --env-file .env pr-sentinel`

Full guide: [docs/deployment.md](docs/deployment.md). To test on a live PR from
your laptop via a tunnel (no deploy): [docs/testing-live.md](docs/testing-live.md).

### As a CI check

```yaml
# .github/workflows/pr-check.yml
- run: pip install pr-sentinel
- run: pr-sentinel analyze --base "origin/${{ github.base_ref }}" --fail-on high
```

## Configuration

Drop a `.pr-sentinel.yml` at the repo root (auto-discovered). All keys are
optional — see [`.pr-sentinel.example.yml`](.pr-sentinel.example.yml) and
[docs/configuration.md](docs/configuration.md).

```yaml
thresholds:
  max_complexity: 10
  max_pr_lines: 400
weights:
  secrets: 50
checks:
  debug_leftovers: true
ignore:
  paths: ["**/migrations/**"]
```

## Architecture

```
diff text ─▶ diffparse ─▶ AnalysisContext ─▶ [analyzers] ─▶ scoring ─▶ report
                                (config, file reader)
```

Each analyzer implements a common `Analyzer` protocol (`analyze(ctx) ->
list[Finding]`), so adding a check is a new module, not a core change. The same
`AnalysisContext` is built by the CLI (from a git working tree) today and by the
GitHub App (from the API) in M2 — the engine doesn't care where the diff comes
from.

```
src/pr_sentinel/
├── diffparse.py        # unified-diff parser (no deps)
├── models.py           # Finding, AnalysisResult, Severity, RiskLevel
├── config.py           # .pr-sentinel.yml model + loader
├── scoring.py          # weighted risk score + banding
├── report.py           # markdown / json / rich-terminal renderers
├── sources.py          # git diff + file-content readers
├── cli.py              # `pr-sentinel analyze` + `metrics`
├── analysis/           # engine + one module per analyzer
├── metrics/            # SQLite store for historical PR-quality metrics
└── server/             # M2: webhook receiver, GitHub client, event handler
```

## Roadmap

- **M1 ✅** — analysis engine + CLI + tests
- **M2 ✅** — GitHub App: FastAPI webhook receiver, HMAC signature verification,
  installation-token auth, PR diff/file fetch, sticky-comment upsert
- **M3 ✅** — richer per-repo config (per-path overrides, inline suppression,
  `min_severity`, custom secret patterns), historical metrics store + `metrics`
  command, and an HTML report (`--format html`)
- **M4 ✅** — deployable container (non-root, `$PORT`, healthcheck) + Render /
  Fly / Docker configs, Makefile workflows, CI image build, deploy + live-test docs
- **M5 ✅** — org rollout: layered config (built-in → `.github` org default →
  repo), rollout gating (repo allowlist, skip archived/forks). See
  [docs/org-rollout.md](docs/org-rollout.md)

## Development

```bash
pip install -e ".[dev]"
ruff check src tests && ruff format --check src tests
mypy
pytest
```

## License

MIT
