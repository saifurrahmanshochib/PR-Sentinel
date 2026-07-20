"""Server settings, loaded from the environment.

The private key may be supplied either inline (``GITHUB_PRIVATE_KEY``) or as a
path to the ``.pem`` file (``GITHUB_PRIVATE_KEY_PATH``); the path form is
resolved lazily so the app can boot in test/CI without a real key on disk.
"""

from __future__ import annotations

from functools import cached_property
from pathlib import Path
from typing import Annotated

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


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

    # --- org rollout controls ---------------------------------------------
    # Allowlist of repo full-names (globs, comma-separated in env). Empty = all.
    # NoDecode: keep the raw env string so the validator can split on commas
    # (pydantic-settings would otherwise try to JSON-decode a list field).
    enabled_repos: Annotated[list[str], NoDecode] = Field(default_factory=list)
    skip_archived: bool = True
    skip_forks: bool = False
    # Repo (in the same owner) holding the org-wide default .pr-sentinel.yml.
    org_defaults_repo: str = ".github"
    # Optional server-level default config file (lowest config layer).
    org_default_config: Path | None = None

    @field_validator("enabled_repos", mode="before")
    @classmethod
    def _split_csv(cls, value: object) -> object:
        if isinstance(value, str):
            return [item.strip() for item in value.split(",") if item.strip()]
        return value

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
