"""Server settings, loaded from the environment.

The private key may be supplied either inline (``GITHUB_PRIVATE_KEY``) or as a
path to the ``.pem`` file (``GITHUB_PRIVATE_KEY_PATH``); the path form is
resolved lazily so the app can boot in test/CI without a real key on disk.
"""

from __future__ import annotations

from functools import cached_property
from pathlib import Path

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class ServerSettings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="GITHUB_", env_file=".env", extra="ignore")

    app_id: str = ""
    webhook_secret: str = ""
    private_key: str = ""
    private_key_path: Path | None = None
    # Overridable for GitHub Enterprise Server.
    api_url: str = "https://api.github.com"
    # Optional SQLite file for historical PR-quality metrics (GITHUB_METRICS_DB).
    metrics_db: Path | None = None

    @model_validator(mode="after")
    def _require_key_source(self) -> ServerSettings:
        if self.private_key or self.private_key_path:
            return self
        # Allow empty config in tests; runtime auth will fail loudly instead.
        return self

    @cached_property
    def resolved_private_key(self) -> str:
        if self.private_key:
            return self.private_key
        if self.private_key_path:
            return self.private_key_path.read_text(encoding="utf-8")
        raise RuntimeError(
            "No GitHub App private key configured: set GITHUB_PRIVATE_KEY or "
            "GITHUB_PRIVATE_KEY_PATH."
        )
