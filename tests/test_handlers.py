from __future__ import annotations

import base64
import json

import pytest

pytest.importorskip("fastapi")
respx = pytest.importorskip("respx")
import httpx  # noqa: E402

from pr_sentinel.report import COMMENT_MARKER  # noqa: E402
from pr_sentinel.server.handlers import handle_pull_request  # noqa: E402

_DIFF = (
    "diff --git a/app/service.py b/app/service.py\n"
    "--- a/app/service.py\n"
    "+++ b/app/service.py\n"
    "@@ -1,0 +1,1 @@\n"
    '+aws = "AKIAIOSFODNN7EXAMPLE"\n'
)


def _payload(action: str = "opened", draft: bool = False) -> dict:
    return {
        "action": action,
        "pull_request": {"number": 5, "head": {"sha": "abc123"}, "draft": draft},
        "repository": {"owner": {"login": "octo"}, "name": "demo"},
        "installation": {"id": 42},
    }


def _mock_common() -> None:
    respx.post(url__regex=r".*/access_tokens$").mock(
        return_value=httpx.Response(201, json={"token": "ghs_t"})
    )
    respx.get(url__regex=r".*/pulls/5$").mock(return_value=httpx.Response(200, text=_DIFF))
    # No repo config -> defaults.
    respx.get(url__regex=r".*/contents/\.pr-sentinel\.yml").mock(return_value=httpx.Response(404))
    # Head content of the changed source file.
    src = base64.b64encode(b'aws = "AKIAIOSFODNN7EXAMPLE"\n').decode()
    respx.get(url__regex=r".*/contents/app/service\.py").mock(
        return_value=httpx.Response(200, json={"encoding": "base64", "content": src})
    )


@respx.mock
async def test_opened_pr_posts_high_risk_comment(server_settings):
    _mock_common()
    respx.get(url__regex=r".*/issues/5/comments").mock(return_value=httpx.Response(200, json=[]))
    create = respx.post(url__regex=r".*/issues/5/comments").mock(
        return_value=httpx.Response(201, json={"id": 1})
    )

    ran = await handle_pull_request(_payload(), server_settings)

    assert ran is True
    assert create.called
    body = json.loads(create.calls.last.request.content)["body"]
    assert COMMENT_MARKER in body
    assert "High risk" in body
    assert "secrets" in body


@respx.mock
async def test_metrics_recorded_when_configured(server_settings, tmp_path):
    from pr_sentinel.metrics import MetricsStore

    _mock_common()
    respx.get(url__regex=r".*/issues/5/comments").mock(return_value=httpx.Response(200, json=[]))
    respx.post(url__regex=r".*/issues/5/comments").mock(
        return_value=httpx.Response(201, json={"id": 1})
    )
    db = tmp_path / "m.db"
    settings = server_settings.model_copy(update={"metrics_db": db})

    await handle_pull_request(_payload(), settings)

    with MetricsStore(db) as store:
        summary = store.summary("octo/demo")
    assert summary.runs == 1
    assert summary.level_counts == {"high": 1}


@respx.mock
async def test_draft_pr_is_skipped(server_settings):
    _mock_common()
    ran = await handle_pull_request(_payload(draft=True), server_settings)
    assert ran is False
    # Nothing should have been fetched.
    assert not respx.calls


@respx.mock
async def test_unhandled_action_skipped(server_settings):
    ran = await handle_pull_request(_payload(action="closed"), server_settings)
    assert ran is False
    assert not respx.calls
