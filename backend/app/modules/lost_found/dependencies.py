from typing import Annotated

from fastapi import Depends, HTTPException, Security
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.exceptions import AppError

bearer = HTTPBearer(auto_error=False)


def get_lost_found_session() -> Session:
    # Bind this dependency to the team's request-scoped session when registering the router.
    raise AppError("SERVICE_UNAVAILABLE", 503, "失物招领尚未接入公共数据库会话")


def get_optional_user_id(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Security(bearer)],
) -> int | None:
    # Bind to shared authentication. A user ID is accepted only after authentication succeeds.
    if credentials is not None:
        raise AppError("SERVICE_UNAVAILABLE", 503, "失物招领尚未接入公共认证")
    return None


SessionDep = Annotated[Session, Depends(get_lost_found_session)]
OptionalUserId = Annotated[int | None, Depends(get_optional_user_id)]


def require_user_id(user_id: OptionalUserId) -> int:
    if user_id is None:
        raise HTTPException(401, "请先登录", headers={"WWW-Authenticate": "Bearer"})
    return user_id


CurrentUserId = Annotated[int, Depends(require_user_id)]
