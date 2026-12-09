from typing import Annotated, Literal

from pydantic import BaseModel, Field, SecretStr, StringConstraints

from app.modules.auth.model import User

Username = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        min_length=3,
        max_length=32,
    ),
]

Nickname = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        min_length=1,
        max_length=20,
    ),
]

Phone = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        pattern=r"^1[3-9][0-9]{9}$",
    ),
]


class RegisterRequest(BaseModel):
    """注册请求。"""

    username: Username
    nickname: Nickname
    phone: Phone
    password: SecretStr = Field(
        min_length=8,
        max_length=64,
    )


class LoginRequest(BaseModel):
    """登录请求。"""

    username: Username
    password: SecretStr = Field(
        min_length=1,
        max_length=64,
    )


class UserPublic(BaseModel):
    """允许对外返回的用户信息。"""

    id: str
    username: str
    nickname: str
    phone: str
    avatar_url: str
    role: Literal["user", "admin"]
    is_active: bool

    @classmethod
    def from_user(cls, user: User) -> "UserPublic":
        return cls(
            id=str(user.id),
            username=user.username,
            nickname=user.nickname,
            phone=user.phone,
            avatar_url=user.avatar_url,
            role=user.role,
            is_active=user.is_active,
        )


class AuthData(BaseModel):
    """认证成功后的响应数据。"""

    access_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_in: int
    user: UserPublic
