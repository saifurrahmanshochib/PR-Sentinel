from __future__ import annotations

import hashlib
import hmac
import json

import pytest

pytest.importorskip("fastapi")
from fastapi.testclient import TestClient

from pr_sentinel.server import main as server_main
from pr_sentinel.server.main import app, get_settings


@pytest.fixture
def client(server_settings):
    app.dependency_overrides[get_settings] = lambda: server_settings
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


def _sign(body: bytes, secret: str = "s3cr3t") -> str:
    return "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()


def test_healthz(client):
    assert client.get("/healthz").json() == {"status": "ok"}


def test_ping_event(client):
    body = json.dumps({"zen": "hi"}).encode()
    resp = client.post(
        "/webhook",
        content=body,
        headers={"X-GitHub-Event": "ping", "X-Hub-Signature-256": _sign(body)},
    )
    assert resp.status_code == 200
    assert resp.json() == {"status": "pong"}


def test_invalid_signature_rejected(client):
    body = b'{"action":"opened"}'
    resp = client.post(
        "/webhook",
        content=body,
        headers={"X-GitHub-Event": "ping", "X-Hub-Signature-256": "sha256=deadbeef"},
    )
    assert resp.status_code == 401


def test_pull_request_dispatched(client, monkeypatch):
    calls: list[dict] = []

    async def fake_handler(payload, settings):
        calls.append(payload)
        return True

    monkeypatch.setattr(server_main, "handle_pull_request", fake_handler)

    body = json.dumps(_payload()).encode()
    resp = client.post(
        "/webhook",
        content=body,
        headers={"X-GitHub-Event": "pull_request", "X-Hub-Signature-256": _sign(body)},
    )
    assert resp.status_code == 200
    assert resp.json() == {"status": "accepted"}
    # Background task ran on client context exit.
    assert calls and calls[0]["action"] == "opened"


def test_unknown_event_ignored(client):
    body = json.dumps({"action": "x"}).encode()
    resp = client.post(
        "/webhook",
        content=body,
        headers={"X-GitHub-Event": "issues", "X-Hub-Signature-256": _sign(body)},
    )
    assert resp.json() == {"status": "ignored"}


def _payload() -> dict:
    return {
        "action": "opened",
        "pull_request": {"number": 5, "head": {"sha": "abc"}, "draft": False},
        "repository": {"owner": {"login": "octo"}, "name": "demo"},
        "installation": {"id": 42},
    }
