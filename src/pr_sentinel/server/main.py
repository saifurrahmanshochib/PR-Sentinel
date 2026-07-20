"""FastAPI webhook receiver — the GitHub App entrypoint.

Flow per request:
    1. read the raw body and verify the ``X-Hub-Signature-256`` HMAC;
    2. dispatch on ``X-GitHub-Event`` (``ping`` -> pong, ``pull_request`` ->
       analyze);
    3. ACK immediately and run the (potentially slow) analysis in a background
       task so we stay within GitHub's delivery timeout.

Run with: ``uvicorn pr_sentinel.server.main:app``.
"""

from __future__ import annotations

import json
from functools import lru_cache
from typing import Annotated, Any

try:
    from fastapi import BackgroundTasks, Depends, FastAPI, Header, HTTPException, Request
except ModuleNotFoundError as exc:  # pragma: no cover - guidance only
    raise SystemExit(
        "The webhook server requires the 'server' extra. Install with:\n"
        '    pip install "pr-sentinel[server]"'
    ) from exc

from pr_sentinel.server.config import ServerSettings
from pr_sentinel.server.handlers import handle_pull_request
from pr_sentinel.server.webhook import verify_signature


@lru_cache
def get_settings() -> ServerSettings:
    return ServerSettings()


app = FastAPI(title="PR Sentinel", version="0.1.0")

SettingsDep = Annotated[ServerSettings, Depends(get_settings)]


@app.get("/healthz")
async def healthz() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/webhook")
async def webhook(
    request: Request,
    background_tasks: BackgroundTasks,
    settings: SettingsDep,
    x_github_event: Annotated[str | None, Header()] = None,
    x_hub_signature_256: Annotated[str | None, Header()] = None,
) -> dict[str, str]:
    body = await request.body()

    if not settings.webhook_secret or not verify_signature(
        body, x_hub_signature_256, settings.webhook_secret
    ):
        raise HTTPException(status_code=401, detail="invalid signature")

    payload: dict[str, Any] = json.loads(body)

    if x_github_event == "ping":
        return {"status": "pong"}

    if x_github_event == "pull_request":
        background_tasks.add_task(handle_pull_request, payload, settings)
        return {"status": "accepted"}

    return {"status": "ignored"}
