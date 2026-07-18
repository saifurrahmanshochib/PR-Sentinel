from __future__ import annotations

import hashlib
import hmac

from pr_sentinel.server.webhook import verify_signature

SECRET = "s3cr3t"


def _sign(body: bytes) -> str:
    return "sha256=" + hmac.new(SECRET.encode(), body, hashlib.sha256).hexdigest()


def test_valid_signature_accepted():
    body = b'{"action":"opened"}'
    assert verify_signature(body, _sign(body), SECRET) is True


def test_tampered_body_rejected():
    body = b'{"action":"opened"}'
    sig = _sign(body)
    assert verify_signature(b'{"action":"closed"}', sig, SECRET) is False


def test_missing_header_rejected():
    assert verify_signature(b"x", None, SECRET) is False


def test_wrong_prefix_rejected():
    assert verify_signature(b"x", "sha1=deadbeef", SECRET) is False
