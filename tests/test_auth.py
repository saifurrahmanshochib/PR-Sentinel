from __future__ import annotations

import pytest

jwt = pytest.importorskip("jwt")

from pr_sentinel.server.auth import create_app_jwt  # noqa: E402


def test_jwt_has_expected_claims(rsa_keys):
    private_pem, public_pem = rsa_keys
    now = 1_700_000_000
    token = create_app_jwt("123456", private_pem, now)

    # verify_exp is off because `now` is a fixed past timestamp for determinism.
    decoded = jwt.decode(token, public_pem, algorithms=["RS256"], options={"verify_exp": False})
    assert decoded["iss"] == "123456"
    # iat is backdated for clock drift; exp is within GitHub's 10-minute limit.
    assert decoded["iat"] == now - 60
    assert 0 < decoded["exp"] - now <= 600


def test_jwt_rejects_wrong_key(rsa_keys):
    private_pem, _ = rsa_keys
    other = pytest.importorskip("cryptography.hazmat.primitives.asymmetric.rsa")
    serialization = pytest.importorskip("cryptography.hazmat.primitives.serialization")
    wrong_pub = (
        other.generate_private_key(public_exponent=65537, key_size=2048)
        .public_key()
        .public_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PublicFormat.SubjectPublicKeyInfo,
        )
        .decode()
    )
    token = create_app_jwt("123456", private_pem, 1_700_000_000)
    with pytest.raises(jwt.InvalidSignatureError):
        jwt.decode(token, wrong_pub, algorithms=["RS256"])
