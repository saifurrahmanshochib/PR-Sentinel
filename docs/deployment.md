# Deployment

The webhook server is a stateless container that listens on `$PORT` (default
`8000`) and exposes `/healthz` for platform health checks. Any Docker host works;
below are three low-friction paths. For all of them you first need the GitHub App
credentials from [self-hosting.md](self-hosting.md).

## Environment variables

| Variable | Required | Notes |
|---|---|---|
| `GITHUB_APP_ID` | ✅ | Numeric app ID |
| `GITHUB_WEBHOOK_SECRET` | ✅ | Verifies `X-Hub-Signature-256` |
| `GITHUB_PRIVATE_KEY` | ✅* | Full `.pem` contents (preferred on PaaS) |
| `GITHUB_PRIVATE_KEY_PATH` | ✅* | Path to the `.pem` (alternative to the above) |
| `GITHUB_METRICS_DB` | — | SQLite path for historical metrics (needs a persistent volume) |
| `GITHUB_API_URL` | — | GitHub Enterprise Server API base |
| `GITHUB_ENABLED_REPOS` | — | Rollout allowlist of `owner/repo` globs (comma-separated) |
| `GITHUB_SKIP_ARCHIVED` | — | Skip archived repos (default `true`) |
| `GITHUB_SKIP_FORKS` | — | Skip forks (default `false`) |
| `GITHUB_ORG_DEFAULTS_REPO` | — | Repo holding the org-wide default config (default `.github`) |
| `PORT` | — | Injected by most platforms; the server honors it |

For gradual org rollout and org-wide defaults, see
[org-rollout.md](org-rollout.md).

\* Provide exactly one of `GITHUB_PRIVATE_KEY` / `GITHUB_PRIVATE_KEY_PATH`.

## Option A — Render (Blueprint, one-click-ish)

1. Push this repo to GitHub.
2. Render Dashboard → **New → Blueprint** → select the repo. It reads
   [`render.yaml`](../render.yaml), builds the Dockerfile, and wires `/healthz`.
3. When prompted, set `GITHUB_APP_ID`, `GITHUB_WEBHOOK_SECRET`, and
   `GITHUB_PRIVATE_KEY` (paste the whole `.pem`).
4. Your public URL is `https://<service>.onrender.com`; the webhook URL is that
   `+ /webhook`.

> The free plan sleeps when idle; the first webhook after a nap may be delayed.

## Option B — Fly.io

```bash
fly launch --no-deploy          # creates the app from fly.toml
fly secrets set GITHUB_APP_ID=123456 GITHUB_WEBHOOK_SECRET=<secret>
fly secrets set GITHUB_PRIVATE_KEY="$(cat github-app.private-key.pem)"
fly deploy
```
Public URL: `https://<app>.fly.dev`. Config lives in [`fly.toml`](../fly.toml)
(health check + autoscale-to-zero already set).

## Option C — any Docker host

```bash
docker build -t pr-sentinel .
docker run -d -p 8000:8000 --env-file .env --name pr-sentinel pr-sentinel
```
Put it behind a TLS-terminating reverse proxy (Caddy, nginx, a load balancer)
and point the App's webhook at `https://<host>/webhook`.

## After deploying

1. Set the GitHub App's **Webhook URL** to `https://<public-host>/webhook`.
2. Install the App on the target repositories.
3. Open a PR and confirm a delivery `200` + a posted comment. The App page's
   **Advanced → Recent Deliveries** has a **Redeliver** button for debugging.

## Persistent metrics (optional)

Metrics use a local SQLite file, so set `GITHUB_METRICS_DB` to a path on a
persistent volume (Fly volume, Render disk). Without a persistent disk the file
resets on redeploy.
