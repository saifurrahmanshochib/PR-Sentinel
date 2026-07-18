"""FastAPI webhook receiver (M2 — stub).

This module is imported only when the ``server`` extra is installed. It is the
Docker entrypoint (``uvicorn pr_sentinel.server.main:app``). The M2
implementation will:

    1. read the raw body and verify the signature (server.webhook.verify_signature);
    2. dispatch on the ``X-GitHub-Event`` header (act on ``pull_request``
       opened/synchronize/reopened);
    3. ACK within GitHub's timeout, then analyze in the background;
    4. run the M1 engine (analysis.engine.run_analysis) and upsert the comment
       (server.github.GitHubClient.upsert_report_comment).

The import guard keeps a helpful message if the extra is missing.
"""

from __future__ import annotations

try:
    from fastapi import FastAPI
except ModuleNotFoundError as exc:  # pragma: no cover - guidance only
    raise SystemExit(
        "The webhook server requires the 'server' extra. Install with:\n"
        '    pip install "pr-sentinel[server]"'
    ) from exc


app = FastAPI(title="PR Sentinel", version="0.1.0")


@app.get("/healthz")
async def healthz() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/webhook")
async def webhook() -> dict[str, str]:  # pragma: no cover - M2
    raise NotImplementedError("M2: verify signature, dispatch pull_request events, analyze")
