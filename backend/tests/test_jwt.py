from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import jwt
import pytest
from pydantic import SecretStr

from app.core import security
from app.core.security import (
    create_access_token,
    decode_access_token,
    get_jwt_secret,
)


@pytest.fixture(autouse=True)
def jwt_settings(monkeypatch):
    """使用独立测试密钥，不依赖本地 .env。"""

    settings = SimpleNamespace(
        jwt_secret_key=SecretStr("test-secret-key-" + "a" * 64),
        jwt_access_token_expire_minutes=120,
    )

    monkeypatch.setattr(
        security,
        "get_settings",
        lambda: settings,
    )


def test_create_and_decode_token():
    token = create_access_token(2)

    assert isinstance(token, str)
    assert decode_access_token(token) == 2


def test_invalid_token():
    with pytest.raises(jwt.InvalidTokenError):
        decode_access_token("invalid-token")


def test_expired_token():
    now = datetime.now(timezone.utc)

    token = jwt.encode(
        {
            "sub": "2",
            "iat": now - timedelta(hours=3),
            "exp": now - timedelta(hours=1),
            "token_type": "access",
        },
        get_jwt_secret(),
        algorithm="HS256",
    )

    with pytest.raises(jwt.ExpiredSignatureError):
        decode_access_token(token)


def test_wrong_signature():
    now = datetime.now(timezone.utc)

    token = jwt.encode(
        {
            "sub": "2",
            "iat": now,
            "exp": now + timedelta(hours=1),
            "token_type": "access",
        },
        "different-secret-key-" + "b" * 64,
        algorithm="HS256",
    )

    with pytest.raises(jwt.InvalidTokenError):
        decode_access_token(token)


def test_invalid_user_id():
    with pytest.raises(ValueError):
        create_access_token(0)


def test_invalid_token_type():
    now = datetime.now(timezone.utc)

    token = jwt.encode(
        {
            "sub": "2",
            "iat": now,
            "exp": now + timedelta(hours=1),
            "token_type": "refresh",
        },
        get_jwt_secret(),
        algorithm="HS256",
    )

    with pytest.raises(jwt.InvalidTokenError):
        decode_access_token(token)
