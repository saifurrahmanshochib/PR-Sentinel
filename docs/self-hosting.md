# Self-hosting the GitHub App (M2)

> The webhook server under `pr_sentinel.server` is implemented. Install the
> `server` extra to run it. (The M1 CLI needs none of this.)

## Why self-host

For private company repos, run PR Sentinel on infrastructure you control so
diffs and file contents never leave your network. Get security sign-off before
granting a hosted app access to private code.

## Create the GitHub App

1. **Settings → Developer settings → GitHub Apps → New GitHub App.**
2. Permissions: **Pull requests** (read/write, for the comment), **Contents**
   (read, to fetch file blobs), **Metadata** (read).
3. Subscribe to the **Pull request** webhook event.
4. Set the **Webhook URL** to `https://<your-host>/webhook` and a strong
   **Webhook secret**.
5. Generate and download a **private key** (`.pem`).

## Configure

The server reads these environment variables:

| Variable | Purpose |
|---|---|
| `GITHUB_APP_ID` | Numeric app ID |
| `GITHUB_WEBHOOK_SECRET` | Secret used to verify `X-Hub-Signature-256` |
| `GITHUB_PRIVATE_KEY_PATH` | Path to the app private key `.pem` |
| `GITHUB_PRIVATE_KEY` | The private key inline (alternative to the path) |
| `GITHUB_API_URL` | Override for GitHub Enterprise Server (optional) |

## Run

```bash
pip install "pr-sentinel[server]"
uvicorn pr_sentinel.server.main:app --host 0.0.0.0 --port 8000
# or
docker compose up --build
```

Point the app's webhook at the running instance and install it on the repos you
want reviewed.

## Data handling

- Signatures are verified before any payload is trusted
  (`server.webhook.verify_signature`).
- Report bodies redact matched secrets (e.g. `AKIA****`); raw diff contents and
  detected secrets are never logged.
