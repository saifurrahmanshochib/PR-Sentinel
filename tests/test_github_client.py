from __future__ import annotations

import base64
import json

import pytest

pytest.importorskip("fastapi")
respx = pytest.importorskip("respx")
import httpx  # noqa: E402

from pr_sentinel.report import COMMENT_MARKER  # noqa: E402
from pr_sentinel.server.github import GitHubClient  # noqa: E402

API = "https://api.github.com"


def _mock_token() -> None:
    respx.post(url__regex=r".*/access_tokens$").mock(
        return_value=httpx.Response(201, json={"token": "ghs_installtoken"})
    )


@respx.mock
async def test_fetch_pr_diff(server_settings):
    _mock_token()
    diff = "diff --git a/x.py b/x.py\n+y = 1\n"
    respx.get(url__regex=r".*/pulls/7$").mock(return_value=httpx.Response(200, text=diff))

    async with GitHubClient(server_settings, 42) as client:
        assert await client.fetch_pr_diff("o", "r", 7) == diff


@respx.mock
async def test_fetch_file_content_decodes_base64(server_settings):
    _mock_token()
    content = "def f():\n    return 1\n"
    respx.get(url__regex=r".*/contents/app/x\.py").mock(
        return_value=httpx.Response(
            200,
            json={"encoding": "base64", "content": base64.b64encode(content.encode()).decode()},
        )
    )
    async with GitHubClient(server_settings, 42) as client:
        assert await client.fetch_file_content("o", "r", "app/x.py", "sha") == content


@respx.mock
async def test_fetch_file_content_missing_returns_none(server_settings):
    _mock_token()
    respx.get(url__regex=r".*/contents/gone\.py").mock(return_value=httpx.Response(404))
    async with GitHubClient(server_settings, 42) as client:
        assert await client.fetch_file_content("o", "r", "gone.py", "sha") is None


@respx.mock
async def test_upsert_creates_when_no_existing_comment(server_settings):
    _mock_token()
    respx.get(url__regex=r".*/issues/3/comments").mock(return_value=httpx.Response(200, json=[]))
    create = respx.post(url__regex=r".*/issues/3/comments").mock(
        return_value=httpx.Response(201, json={"id": 999})
    )
    async with GitHubClient(server_settings, 42) as client:
        await client.upsert_report_comment("o", "r", 3, "hello body")

    assert create.called
    assert json.loads(create.calls.last.request.content)["body"] == "hello body"


@respx.mock
async def test_upsert_edits_existing_comment(server_settings):
    _mock_token()
    respx.get(url__regex=r".*/issues/3/comments").mock(
        return_value=httpx.Response(200, json=[{"id": 555, "body": f"old {COMMENT_MARKER}"}])
    )
    patch = respx.patch(url__regex=r".*/issues/comments/555").mock(
        return_value=httpx.Response(200, json={"id": 555})
    )
    async with GitHubClient(server_settings, 42) as client:
        await client.upsert_report_comment("o", "r", 3, "new body")

    assert patch.called
    assert json.loads(patch.calls.last.request.content)["body"] == "new body"
