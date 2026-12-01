import uuid
from datetime import timedelta

import pytest

from app.core.clock import utcnow
from app.core.errors import Unauthorized
from app.core.security import (
    ACCESS_TOKEN,
    REFRESH_TOKEN,
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    verify_password,
)


def test_password_hash_roundtrip():
    hashed = hash_password("correct-horse-1")
    assert hashed.startswith("$argon2")
    assert verify_password("correct-horse-1", hashed)
    assert not verify_password("correct-horse-2", hashed)


def test_verify_handles_garbage_hash():
    assert verify_password("whatever", "not-a-hash") is False


def test_access_token_contains_user_and_role():
    user_id = uuid.uuid4()
    payload = decode_token(create_access_token(user_id, "admin"), ACCESS_TOKEN)
    assert payload["sub"] == user_id
    assert payload["role"] == "admin"
    assert payload["type"] == ACCESS_TOKEN


def test_expired_token_is_rejected():
    token = create_access_token(uuid.uuid4(), "user", now=utcnow() - timedelta(hours=1))
    with pytest.raises(Unauthorized) as error:
        decode_token(token, ACCESS_TOKEN)
    assert error.value.code == "token_expired"


def test_tampered_token_is_rejected():
    token = create_access_token(uuid.uuid4(), "user")
    header, payload, signature = token.split(".")
    forged = ".".join([header, payload, signature[::-1]])
    with pytest.raises(Unauthorized) as error:
        decode_token(forged, ACCESS_TOKEN)
    assert error.value.code == "invalid_token"


@pytest.mark.parametrize("token_type, expected", [(ACCESS_TOKEN, REFRESH_TOKEN), (REFRESH_TOKEN, ACCESS_TOKEN)])
def test_token_type_is_checked(token_type, expected):
    user_id = uuid.uuid4()
    token = create_access_token(user_id, "user") if token_type == ACCESS_TOKEN else create_refresh_token(user_id).token
    with pytest.raises(Unauthorized):
        decode_token(token, expected)
