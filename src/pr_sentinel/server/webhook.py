"""Webhook signature verification (M2 — stub).

GitHub signs each webhook with an HMAC-SHA256 of the raw body using the app's
webhook secret, sent in the ``X-Hub-Signature-256`` header. The receiver MUST
verify this before trusting any payload. This helper has no optional
dependencies, so it can be implemented and unit-tested independently of FastAPI.
"""

from __future__ import annotations

import hashlib
import hmac


def verify_signature(body: bytes, signature_header: str | None, secret: str) -> bool:
    """Constant-time verification of an ``X-Hub-Signature-256`` header.

    Fully implemented (the crypto has no heavy deps) so M2 can wire it straight
    into the FastAPI receiver.
    """
    if not signature_header or not signature_header.startswith("sha256="):
        return False
    expected = hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
    provided = signature_header.removeprefix("sha256=")
    return hmac.compare_digest(expected, provided)
