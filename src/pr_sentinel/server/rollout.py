"""Rollout gating — decide whether to review a given repository.

Lets an org enable PR Sentinel gradually: an allowlist of repo globs, plus
skips for archived repos and forks. All inputs come from the webhook's
``repository`` object, so no extra API calls are needed.
"""

from __future__ import annotations

from dataclasses import dataclass
from fnmatch import fnmatch
from typing import Any

from pr_sentinel.server.config import ServerSettings


@dataclass
class RolloutDecision:
    review: bool
    reason: str


def evaluate_rollout(repository: dict[str, Any], settings: ServerSettings) -> RolloutDecision:
    full_name = repository.get("full_name") or ""

    if settings.skip_archived and repository.get("archived"):
        return RolloutDecision(False, "repository is archived")
    if settings.skip_forks and repository.get("fork"):
        return RolloutDecision(False, "repository is a fork")
    if settings.enabled_repos and not _in_allowlist(full_name, settings.enabled_repos):
        return RolloutDecision(False, f"{full_name} not in enabled_repos allowlist")

    return RolloutDecision(True, "allowed")


def _in_allowlist(full_name: str, patterns: list[str]) -> bool:
    return any(fnmatch(full_name, pattern) for pattern in patterns)
