"""Translate a ``pull_request`` webhook into an analysis + posted comment.

This is the seam where M2 (GitHub I/O) meets M1 (the analysis engine): it
builds the same :class:`~pr_sentinel.analysis.base.AnalysisContext` the CLI
builds, then reuses :func:`~pr_sentinel.analysis.engine.run_analysis` verbatim.
"""

from __future__ import annotations

import asyncio
import logging
import time
from pathlib import PurePosixPath
from typing import Any

import yaml

from pr_sentinel.analysis.base import AnalysisContext
from pr_sentinel.analysis.engine import run_analysis
from pr_sentinel.config import Config
from pr_sentinel.diffparse import DiffFile, parse_diff
from pr_sentinel.metrics import MetricsStore
from pr_sentinel.models import AnalysisResult
from pr_sentinel.report import render_markdown
from pr_sentinel.server.config import ServerSettings
from pr_sentinel.server.github import GitHubClient

logger = logging.getLogger("pr_sentinel.server")

# PR actions worth (re)analyzing.
_HANDLED_ACTIONS = {"opened", "synchronize", "reopened", "ready_for_review"}

_CONFIG_PATH = ".pr-sentinel.yml"


async def handle_pull_request(payload: dict[str, Any], settings: ServerSettings) -> bool:
    """Process one pull_request event. Returns True if analysis ran."""
    action = payload.get("action")
    if action not in _HANDLED_ACTIONS:
        logger.info("ignoring pull_request action=%s", action)
        return False

    pr = payload["pull_request"]
    if pr.get("draft") and action != "ready_for_review":
        logger.info("ignoring draft PR #%s", pr.get("number"))
        return False

    repo = payload["repository"]
    owner = repo["owner"]["login"]
    name = repo["name"]
    number = pr["number"]
    head_sha = pr["head"]["sha"]
    installation_id = payload["installation"]["id"]

    async with GitHubClient(settings, installation_id) as client:
        diff_text = await client.fetch_pr_diff(owner, name, number)
        files = parse_diff(diff_text)

        config = await _load_config(client, owner, name, head_sha)
        contents = await _prefetch_contents(client, owner, name, head_sha, files, config)

        ctx = AnalysisContext(
            files=files,
            config=config,
            read_new_file=lambda path: contents.get(path),
        )
        result = run_analysis(ctx)
        await client.upsert_report_comment(owner, name, number, render_markdown(result))

    _record_metrics(settings, f"{owner}/{name}", number, result)

    logger.info(
        "analyzed %s/%s#%s: %s risk (%s), %d findings",
        owner,
        name,
        number,
        result.risk_level.value,
        result.risk_score,
        len(result.findings),
    )
    return True


def _record_metrics(
    settings: ServerSettings, repo: str, number: int, result: AnalysisResult
) -> None:
    if settings.metrics_db is None:
        return
    try:
        with MetricsStore(settings.metrics_db) as store:
            store.record(repo, number, result, int(time.time()))
    except Exception:
        # Metrics must never break the review path.
        logger.warning("failed to record metrics for %s#%s", repo, number, exc_info=True)


async def _load_config(client: GitHubClient, owner: str, name: str, ref: str) -> Config:
    raw = await client.fetch_file_content(owner, name, _CONFIG_PATH, ref)
    if not raw:
        return Config()
    try:
        return Config.model_validate(yaml.safe_load(raw) or {})
    except Exception:
        logger.warning("invalid %s in %s/%s; using defaults", _CONFIG_PATH, owner, name)
        return Config()


async def _prefetch_contents(
    client: GitHubClient,
    owner: str,
    name: str,
    ref: str,
    files: list[DiffFile],
    config: Config,
) -> dict[str, str]:
    """Fetch head-ref content for the files the engine needs, concurrently."""
    wanted = [
        f.path
        for f in files
        if not f.is_deleted and not f.is_binary and PurePosixPath(f.path).suffix == ".py"
    ]
    results = await asyncio.gather(
        *(client.fetch_file_content(owner, name, path, ref) for path in wanted)
    )
    return {
        path: content for path, content in zip(wanted, results, strict=True) if content is not None
    }
