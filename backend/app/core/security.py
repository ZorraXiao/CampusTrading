from datetime import datetime, timedelta, timezone

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from argon2.low_level import Type

from app.core.config import get_settings

JWT_ALGORITHM = "HS256"

# Argon2id 密码哈希配置
password_hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65536,
    parallelism=4,
    hash_len=32,
    salt_len=16,
    type=Type.ID,
)


def hash_password(password: str) -> str:
    """生成密码哈希。"""
    return password_hasher.hash(password)


def verify_password(
    plain_password: str,
    password_hash: str,
) -> bool:
    """验证密码。"""
    try:
        return password_hasher.verify(
            password_hash,
            plain_password,
        )
    except (VerificationError, InvalidHashError):
        return False


def password_needs_rehash(password_hash: str) -> bool:
    """检查密码哈希是否需要升级。"""
    try:
        return password_hasher.check_needs_rehash(password_hash)
    except (InvalidHashError, ValueError):
        return True


def get_jwt_secret() -> str:
    """获取并检查 JWT 密钥。"""
    settings = get_settings()

    if settings.jwt_secret_key is None:
        raise RuntimeError("JWT_SECRET_KEY is not configured")

    secret = settings.jwt_secret_key.get_secret_value()

    if len(secret.encode("utf-8")) < 32:
        raise RuntimeError("JWT_SECRET_KEY must contain at least 32 bytes")

    return secret


def create_access_token(user_id: int) -> str:
    """为指定用户签发访问令牌。"""
    settings = get_settings()
    now = datetime.now(timezone.utc)

    if not 0 < user_id <= 2**64 - 1:
        raise ValueError("Invalid user ID")

    if settings.jwt_access_token_expire_minutes <= 0:
        raise RuntimeError("Invalid token expiration")

    expires_at = now + timedelta(minutes=settings.jwt_access_token_expire_minutes)

    payload = {
        "sub": str(user_id),
        "iat": now,
        "exp": expires_at,
        "token_type": "access",
    }

    return jwt.encode(
        payload,
        get_jwt_secret(),
        algorithm=JWT_ALGORITHM,
    )


def decode_access_token(token: str) -> int:
    """校验访问令牌并返回用户 ID。"""
    payload = jwt.decode(
        token,
        get_jwt_secret(),
        algorithms=[JWT_ALGORITHM],
        options={
            "require": ["sub", "iat", "exp", "token_type"],
        },
    )

    if payload.get("token_type") != "access":
        raise jwt.InvalidTokenError("Invalid token type")

    subject = payload.get("sub")

    if (
        not isinstance(subject, str)
        or not subject.isascii()
        or not subject.isdecimal()
        or len(subject) > 20
    ):
        raise jwt.InvalidTokenError("Invalid token subject")

    user_id = int(subject)

    if not 0 < user_id <= 2**64 - 1:
        raise jwt.InvalidTokenError("Invalid user ID")

    return user_id
