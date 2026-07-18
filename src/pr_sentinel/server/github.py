"""GitHub API adapter (M2 — stub).

Responsibilities in M2:
  * mint a JWT from the app's private key, exchange it for an installation
    access token (short-lived, per-installation);
  * fetch a PR's unified diff and changed-file blobs to build a
    :class:`~pr_sentinel.analysis.base.AnalysisContext`;
  * upsert the sticky report comment (find the existing comment by
    :data:`~pr_sentinel.report.COMMENT_MARKER`, then create or update).

Left unimplemented so M1 does not depend on the optional ``server`` extras
(``githubkit``, ``pyjwt``). Signatures are stable so M2 fills in the bodies.
"""

from __future__ import annotations

from pr_sentinel.analysis.base import AnalysisContext, FileReader
from pr_sentinel.config import Config
from pr_sentinel.diffparse import parse_diff


class GitHubClient:
    """Thin wrapper over the GitHub REST API for a single installation."""

    def __init__(self, app_id: str, private_key: str, installation_id: int) -> None:
        self._app_id = app_id
        self._private_key = private_key
        self._installation_id = installation_id

    async def installation_token(self) -> str:
        raise NotImplementedError("M2: JWT -> installation access token exchange")

    async def fetch_pr_diff(self, owner: str, repo: str, number: int) -> str:
        raise NotImplementedError("M2: GET .../pulls/{number} with diff media type")

    def file_reader(self, owner: str, repo: str, ref: str) -> FileReader:
        raise NotImplementedError("M2: read blob contents at head ref")

    async def upsert_report_comment(self, owner: str, repo: str, number: int, body: str) -> None:
        raise NotImplementedError("M2: find COMMENT_MARKER comment, then create/update")

    async def build_context(
        self, owner: str, repo: str, number: int, head_ref: str, config: Config
    ) -> AnalysisContext:
        """Assemble an AnalysisContext from a live PR (M2)."""
        diff_text = await self.fetch_pr_diff(owner, repo, number)
        return AnalysisContext(
            files=parse_diff(diff_text),
            config=config,
            read_new_file=self.file_reader(owner, repo, head_ref),
        )
