"""GitHub App authentication — minting the app JWT.

A GitHub App authenticates in two steps:
  1. Sign a short-lived JWT (RS256) with the app's private key. `iss` is the
     app id; `exp` must be <= 10 minutes out. GitHub allows up to 60s of clock
     drift, so we backdate `iat` by 60s.
  2. Exchange that JWT for a per-installation access token (see
     :class:`~pr_sentinel.server.github.GitHubClient`).
"""

from __future__ import annotations

import jwt

# GitHub rejects JWTs with exp more than 10 minutes in the future.
_MAX_JWT_TTL_SECONDS = 9 * 60
_CLOCK_DRIFT_SECONDS = 60


def create_app_jwt(app_id: str, private_key: str, now: int) -> str:
    """Create a signed app JWT. ``now`` is a Unix timestamp (seconds)."""
    payload = {
        "iat": now - _CLOCK_DRIFT_SECONDS,
        "exp": now + _MAX_JWT_TTL_SECONDS,
        "iss": app_id,
    }
    return jwt.encode(payload, private_key, algorithm="RS256")
