"""Async GitHub REST client for a single installation.

Uses ``httpx`` directly (rather than a generated SDK) so the exact requests are
visible and easily mocked in tests. Responsibilities:

  * exchange the app JWT for a short-lived installation access token;
  * fetch a PR's unified diff and the head-ref content of changed files;
  * upsert the sticky report comment (found via
    :data:`~pr_sentinel.report.COMMENT_MARKER`).
"""

from __future__ import annotations

import base64
import time
from types import TracebackType

import httpx

from pr_sentinel.report import COMMENT_MARKER
from pr_sentinel.server.auth import create_app_jwt
from pr_sentinel.server.config import ServerSettings

_DIFF_MEDIA_TYPE = "application/vnd.github.v3.diff"
_JSON_MEDIA_TYPE = "application/vnd.github+json"


class GitHubClient:
    """Thin async wrapper over the GitHub REST API for one installation."""

    def __init__(self, settings: ServerSettings, installation_id: int) -> None:
        self._settings = settings
        self._installation_id = installation_id
        self._client = httpx.AsyncClient(base_url=settings.api_url, timeout=15.0)
        self._token: str | None = None

    async def __aenter__(self) -> GitHubClient:
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        await self.aclose()

    async def aclose(self) -> None:
        await self._client.aclose()

    # -- auth ---------------------------------------------------------------

    async def _installation_token(self) -> str:
        if self._token is not None:
            return self._token
        app_jwt = create_app_jwt(
            self._settings.app_id, self._settings.resolved_private_key, int(time.time())
        )
        resp = await self._client.post(
            f"/app/installations/{self._installation_id}/access_tokens",
            headers={"Authorization": f"Bearer {app_jwt}", "Accept": _JSON_MEDIA_TYPE},
        )
        resp.raise_for_status()
        self._token = str(resp.json()["token"])
        return self._token

    async def _auth_headers(self, accept: str = _JSON_MEDIA_TYPE) -> dict[str, str]:
        token = await self._installation_token()
        return {"Authorization": f"token {token}", "Accept": accept}

    # -- reads --------------------------------------------------------------

    async def fetch_pr_diff(self, owner: str, repo: str, number: int) -> str:
        resp = await self._client.get(
            f"/repos/{owner}/{repo}/pulls/{number}",
            headers=await self._auth_headers(_DIFF_MEDIA_TYPE),
        )
        resp.raise_for_status()
        return resp.text

    async def fetch_file_content(
        self, owner: str, repo: str, path: str, ref: str | None = None
    ) -> str | None:
        """Return the decoded content of ``path`` at ``ref`` (or the default
        branch when ``ref`` is None), or None if absent."""
        resp = await self._client.get(
            f"/repos/{owner}/{repo}/contents/{path}",
            params={"ref": ref} if ref else None,
            headers=await self._auth_headers(),
        )
        if resp.status_code == 404:
            return None
        resp.raise_for_status()
        payload = resp.json()
        if payload.get("encoding") != "base64" or "content" not in payload:
            return None
        try:
            return base64.b64decode(payload["content"]).decode("utf-8")
        except (ValueError, UnicodeDecodeError):
            return None

    # -- writes -------------------------------------------------------------

    async def _find_report_comment(self, owner: str, repo: str, number: int) -> int | None:
        resp = await self._client.get(
            f"/repos/{owner}/{repo}/issues/{number}/comments",
            params={"per_page": 100},
            headers=await self._auth_headers(),
        )
        resp.raise_for_status()
        for comment in resp.json():
            if COMMENT_MARKER in comment.get("body", ""):
                return int(comment["id"])
        return None

    async def upsert_report_comment(self, owner: str, repo: str, number: int, body: str) -> None:
        """Create the report comment, or edit the existing one in place."""
        headers = await self._auth_headers()
        existing = await self._find_report_comment(owner, repo, number)
        if existing is None:
            resp = await self._client.post(
                f"/repos/{owner}/{repo}/issues/{number}/comments",
                json={"body": body},
                headers=headers,
            )
        else:
            resp = await self._client.patch(
                f"/repos/{owner}/{repo}/issues/comments/{existing}",
                json={"body": body},
                headers=headers,
            )
        resp.raise_for_status()
