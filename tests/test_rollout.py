from __future__ import annotations

import pytest

pytest.importorskip("fastapi")

from pr_sentinel.server.config import ServerSettings
from pr_sentinel.server.rollout import evaluate_rollout


def _repo(full_name="octo/demo", archived=False, fork=False):
    return {"full_name": full_name, "archived": archived, "fork": fork}


def test_default_allows_everything():
    assert evaluate_rollout(_repo(), ServerSettings()).review is True


def test_archived_skipped_by_default():
    decision = evaluate_rollout(_repo(archived=True), ServerSettings())
    assert decision.review is False
    assert "archived" in decision.reason


def test_fork_skipped_when_configured():
    settings = ServerSettings(skip_forks=True)
    assert evaluate_rollout(_repo(fork=True), settings).review is False
    # Forks allowed by default.
    assert evaluate_rollout(_repo(fork=True), ServerSettings()).review is True


def test_allowlist_gates_repos():
    settings = ServerSettings(enabled_repos=["octo/*"])
    assert evaluate_rollout(_repo("octo/demo"), settings).review is True
    assert evaluate_rollout(_repo("other/thing"), settings).review is False


def test_allowlist_parsed_from_csv_env(monkeypatch):
    monkeypatch.setenv("GITHUB_ENABLED_REPOS", "octo/*, acme/service")
    settings = ServerSettings()
    assert settings.enabled_repos == ["octo/*", "acme/service"]
    assert evaluate_rollout(_repo("acme/service"), settings).review is True
    assert evaluate_rollout(_repo("acme/other"), settings).review is False
