"""跑腿模块的临时身份依赖。

当前仓库的认证模块（``app/modules/auth``）尚未实现，为支持阶段三联调，
暂时通过 ``X-User-Id`` 请求头确定当前用户，并校验用户存在且未被封禁。

注意：
* 该方式仅用于本地开发与前后端联调，不符合《API 通用规范》的生产身份来源要求；
* 成员 7 完成 JWT 认证后，应把本文件替换为共享的 ``get_current_user`` 依赖，
  业务 Service 无需改动。
"""

from typing import Annotated

from fastapi import Depends, Header
from sqlalchemy.orm import Session

from app.core.exceptions import AppError
from app.modules.errand.database import get_db
from app.modules.errand.models import User

UserHeader = Annotated[
    str | None,
    Header(
        alias="X-User-Id",
        description="临时联调身份：当前登录用户 ID（待认证模块完成后移除）",
    ),
]


def _load_user(raw_user_id: str | None, db: Session) -> User:
    if raw_user_id is None or not raw_user_id.strip():
        raise AppError(
            code="UNAUTHENTICATED",
            status_code=401,
            message="请先登录",
        )

    value = raw_user_id.strip()
    if not value.isdigit() or int(value) <= 0:
        raise AppError(
            code="UNAUTHENTICATED",
            status_code=401,
            message="登录状态无效，请重新登录",
        )

    user = db.get(User, int(value))
    if user is None:
        raise AppError(
            code="UNAUTHENTICATED",
            status_code=401,
            message="登录状态无效，请重新登录",
        )
    if not user.is_active:
        raise AppError(
            code="FORBIDDEN",
            status_code=403,
            message="账号已被停用",
        )
    return user


def get_current_user(
    x_user_id: UserHeader = None,
    db: Session = Depends(get_db),
) -> User:
    return _load_user(x_user_id, db)


def get_optional_user(
    x_user_id: UserHeader = None,
    db: Session = Depends(get_db),
) -> User | None:
    if x_user_id is None or not x_user_id.strip():
        return None
    return _load_user(x_user_id, db)
