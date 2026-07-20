# Testing against a live PR (local + tunnel)

Run the server on your machine and expose it with a tunnel so GitHub can deliver
webhooks — no deploy needed. For a permanent public URL instead, see
[deployment.md](deployment.md).

## 1. Start a tunnel

```bash
# Cloudflare (no signup)
cloudflared tunnel --url http://localhost:8000
# or ngrok
ngrok http 8000
```
Copy the printed `https://…` URL. Your **webhook URL** is that URL + `/webhook`.

## 2. Create the GitHub App

**Settings → Developer settings → GitHub Apps → New GitHub App**:

- **Webhook URL**: `<tunnel-url>/webhook`
- **Webhook secret**: `python3 -c "import secrets;print(secrets.token_hex(32))"`
- **Permissions**: Pull requests → **Read & write**; Contents → **Read-only**;
  Metadata → **Read-only**
- **Subscribe to events**: **Pull request**

Create it, note the **App ID**, then **Generate a private key** and move the
`.pem` into the repo root as `github-app.private-key.pem`.

## 3. Configure and run

```bash
cp .env.example .env      # then fill in APP_ID / WEBHOOK_SECRET / PRIVATE_KEY_PATH
make run                  # or: .venv/bin/pr-sentinel-server
make smoke                # -> {"status":"ok"}
```

## 4. Install + open a PR

Install the App on a throwaway repo, then:

```bash
git checkout -b test-pr-sentinel
printf 'aws_key = "AKIAIOSFODNN7EXAMPLE"\n\ndef f(x):\n    print(x)  # TODO\n' > risky.py
git add risky.py && git commit -m "test: trigger pr-sentinel" && git push -u origin test-pr-sentinel
```
Open the PR — a **PR Sentinel** comment appears within a couple of seconds, and
updates in place on each new push.

## Troubleshooting

| Symptom | Fix |
|---|---|
| No delivery listed | Tunnel/server down, or wrong webhook URL. `curl <tunnel>/healthz`. |
| Delivery `401` | `.env` secret ≠ App secret. Fix and **restart** the server. |
| `200` but no comment | Missing **Pull requests: write**; re-accept permissions on the install. |
| Complexity findings missing | Missing **Contents: read** (can't fetch file bodies). |
| Tunnel URL changed | Free tunnels rotate on restart — update the App's Webhook URL. |

> Restart the server after any `.env` change — settings are read once at boot.
