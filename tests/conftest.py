"""Shared test fixtures and builders."""

from __future__ import annotations

from collections.abc import Mapping

import pytest

from pr_sentinel.analysis.base import AnalysisContext
from pr_sentinel.config import Config
from pr_sentinel.diffparse import parse_diff


def make_context(
    diff_text: str, files: Mapping[str, str] | None = None, config: Config | None = None
) -> AnalysisContext:
    """Build an AnalysisContext from diff text and optional new-file contents."""
    contents = dict(files or {})
    return AnalysisContext(
        files=parse_diff(diff_text),
        config=config or Config(),
        read_new_file=lambda path: contents.get(path),
    )


@pytest.fixture
def build_context():
    return make_context


@pytest.fixture
def config() -> Config:
    return Config()


@pytest.fixture(scope="session")
def rsa_keys() -> tuple[str, str]:
    """A throwaway RSA keypair (private_pem, public_pem) for JWT signing tests."""
    crypto = pytest.importorskip("cryptography.hazmat.primitives.asymmetric.rsa")
    serialization = pytest.importorskip("cryptography.hazmat.primitives.serialization")

    key = crypto.generate_private_key(public_exponent=65537, key_size=2048)
    private_pem = key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    ).decode()
    public_pem = (
        key.public_key()
        .public_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PublicFormat.SubjectPublicKeyInfo,
        )
        .decode()
    )
    return private_pem, public_pem


@pytest.fixture
def server_settings(rsa_keys: tuple[str, str]):
    pytest.importorskip("fastapi")
    from pr_sentinel.server.config import ServerSettings

    private_pem, _ = rsa_keys
    return ServerSettings(
        app_id="123456",
        webhook_secret="s3cr3t",
        private_key=private_pem,
        api_url="https://api.github.com",
    )
