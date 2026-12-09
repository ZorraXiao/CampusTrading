from typing import Annotated

import jwt
from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.security import decode_access_token
from app.db.session import get_db
from app.modules.auth.model import User

bearer_scheme = HTTPBearer(auto_error=False)

SessionDep = Annotated[Session, Depends(get_db)]

CredentialsDep = Annotated[
    HTTPAuthorizationCredentials | None,
    Depends(bearer_scheme),
]


def unauthorized(message: str = "请先登录") -> HTTPException:
    """生成统一未认证异常。"""
    return HTTPException(
        status_code=401,
        detail=message,
        headers={"WWW-Authenticate": "Bearer"},
    )


def get_optional_user(
    request: Request,
    credentials: CredentialsDep,
    db: SessionDep,
) -> User | None:
    """允许匿名访问，但拒绝无效认证凭据。"""

    if credentials is None:
        if request.headers.get("Authorization") is not None:
            raise unauthorized("认证凭据格式错误")

        return None

    try:
        user_id = decode_access_token(credentials.credentials)

    except jwt.ExpiredSignatureError:
        raise unauthorized("登录已过期，请重新登录") from None

    except jwt.InvalidTokenError:
        raise unauthorized("登录凭据无效") from None

    user = db.get(User, user_id)

    if user is None:
        raise unauthorized("用户不存在")

    if not user.is_active:
        raise HTTPException(
            status_code=403,
            detail="账号已被封禁",
        )

    return user


def get_current_user(
    user: Annotated[User | None, Depends(get_optional_user)],
) -> User:
    """获取必须登录的当前用户。"""

    if user is None:
        raise unauthorized()

    return user


def require_admin(
    user: Annotated[User, Depends(get_current_user)],
) -> User:
    """检查管理员权限。"""

    if user.role != "admin":
        raise HTTPException(
            status_code=403,
            detail="没有管理员权限",
        )

    return user


CurrentUser = Annotated[User, Depends(get_current_user)]

OptionalUser = Annotated[User | None, Depends(get_optional_user)]

AdminUser = Annotated[User, Depends(require_admin)]
