# Org rollout & org-wide default config

For rolling PR Sentinel out across many (including private) repositories in an
organization, M5 adds two things: **layered configuration** so you set defaults
once org-wide, and **rollout gating** so you can enable it gradually.

## Layered configuration

Effective config for a PR is the deep-merge of up to three layers, later
winning:

1. **Built-in defaults** — the values shipped in the code.
2. **Org-wide default** — `.pr-sentinel.yml` in the `<owner>/.github` repository
   (GitHub's convention for org defaults), read from its default branch.
3. **Repo config** — `.pr-sentinel.yml` in the PR's repo, at the PR head commit.

Nested sections (`thresholds`, `weights`, `checks`, …) merge key-by-key, so a
repo can override a single threshold without restating the rest. Lists (e.g.
`custom_secret_patterns`, `ignore.paths`) are **replaced** by the later layer,
not appended — restate the full list to change it.

You can also set a server-level base layer (below the org default) with
`GITHUB_ORG_DEFAULT_CONFIG=/path/to/defaults.yml` — useful when you don't want a
`.github` repo.

**Example.** Org default in `octo/.github/.pr-sentinel.yml`:

```yaml
weights: { secrets: 80 }
checks: { debug_leftovers: true }
min_severity: warning
```

A repo relaxes just complexity in `octo/legacy-service/.pr-sentinel.yml`:

```yaml
overrides:
  - paths: ["**/*.py"]
    thresholds: { max_complexity: 20 }
```

The legacy repo inherits the org's secret weighting and `min_severity` while
loosening complexity locally.

## Rollout gating

Control which repositories the app acts on, via server env vars:

| Variable | Default | Effect |
|---|---|---|
| `GITHUB_ENABLED_REPOS` | *(empty = all)* | Comma-separated allowlist of `owner/repo` globs, e.g. `octo/*,acme/api` |
| `GITHUB_SKIP_ARCHIVED` | `true` | Skip archived repositories |
| `GITHUB_SKIP_FORKS` | `false` | Skip forks |
| `GITHUB_ORG_DEFAULTS_REPO` | `.github` | Repo holding the org-wide default config |

All gating decisions use fields already in the webhook payload, so skipped repos
cost no API calls. A typical phased rollout:

```bash
# Week 1 — pilot
GITHUB_ENABLED_REPOS=octo/payments-api
# Week 2 — a team
GITHUB_ENABLED_REPOS=octo/payments-*,octo/checkout-*
# GA — everything (remove the var)
```

Install the App on the org (All repositories, or a selected set) once; the
allowlist then governs which installed repos actually get reviewed.
