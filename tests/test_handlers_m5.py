from __future__ import annotations

import base64
import json

import pytest

pytest.importorskip("fastapi")
respx = pytest.importorskip("respx")
import httpx  # noqa: E402

from pr_sentinel.server.handlers import handle_pull_request  # noqa: E402

_DIFF = (
    "diff --git a/app/service.py b/app/service.py\n"
    "--- a/app/service.py\n"
    "+++ b/app/service.py\n"
    "@@ -1,0 +1,1 @@\n"
    '+aws = "AKIAIOSFODNN7EXAMPLE"\n'
)


def _payload(action="opened", archived=False):
    return {
        "action": action,
        "pull_request": {"number": 5, "head": {"sha": "abc"}, "draft": False},
        "repository": {
            "owner": {"login": "octo"},
            "name": "demo",
            "full_name": "octo/demo",
            "archived": archived,
        },
        "installation": {"id": 42},
    }


def _config_response(yaml_text: bytes) -> httpx.Response:
    content = base64.b64encode(yaml_text).decode()
    return httpx.Response(200, json={"encoding": "base64", "content": content})


def _mock_core() -> None:
    respx.post(url__regex=r".*/access_tokens$").mock(
        return_value=httpx.Response(201, json={"token": "ghs_t"})
    )
    respx.get(url__regex=r".*/pulls/5$").mock(return_value=httpx.Response(200, text=_DIFF))
    src = base64.b64encode(b'aws = "AKIAIOSFODNN7EXAMPLE"\n').decode()
    respx.get(url__regex=r".*/repos/octo/demo/contents/app/service\.py").mock(
        return_value=httpx.Response(200, json={"encoding": "base64", "content": src})
    )


@respx.mock
async def test_org_default_config_applies(server_settings):
    _mock_core()
    # Org-wide default (in octo/.github) disables the secrets analyzer.
    respx.get(url__regex=r".*/repos/octo/\.github/contents/\.pr-sentinel\.yml").mock(
        return_value=_config_response(b"checks:\n  secrets: false\n")
    )
    # Repo has no own config.
    respx.get(url__regex=r".*/repos/octo/demo/contents/\.pr-sentinel\.yml").mock(
        return_value=httpx.Response(404)
    )
    respx.get(url__regex=r".*/issues/5/comments").mock(return_value=httpx.Response(200, json=[]))
    create = respx.post(url__regex=r".*/issues/5/comments").mock(
        return_value=httpx.Response(201, json={"id": 1})
    )

    ran = await handle_pull_request(_payload(), server_settings)

    assert ran is True
    body = json.loads(create.calls.last.request.content)["body"]
    # Org default turned secrets off, so the AWS key is not reported.
    assert "secrets" not in body


@respx.mock
async def test_repo_config_overrides_org_default(server_settings):
    _mock_core()
    respx.get(url__regex=r".*/repos/octo/\.github/contents/\.pr-sentinel\.yml").mock(
        return_value=_config_response(b"checks:\n  secrets: false\n")
    )
    # Repo re-enables secrets, overriding the org default.
    respx.get(url__regex=r".*/repos/octo/demo/contents/\.pr-sentinel\.yml").mock(
        return_value=_config_response(b"checks:\n  secrets: true\n")
    )
    respx.get(url__regex=r".*/issues/5/comments").mock(return_value=httpx.Response(200, json=[]))
    create = respx.post(url__regex=r".*/issues/5/comments").mock(
        return_value=httpx.Response(201, json={"id": 1})
    )

    await handle_pull_request(_payload(), server_settings)

    body = json.loads(create.calls.last.request.content)["body"]
    assert "secrets" in body


@respx.mock
async def test_archived_repo_skipped_without_api_calls(server_settings):
    ran = await handle_pull_request(_payload(archived=True), server_settings)
    assert ran is False
    assert not respx.calls


@respx.mock
async def test_allowlist_skips_unlisted_repo(server_settings):
    settings = server_settings.model_copy(update={"enabled_repos": ["acme/*"]})
    ran = await handle_pull_request(_payload(), settings)
    assert ran is False
    assert not respx.calls
