import secrets
from functools import lru_cache

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import AppError
from app.core.security import (
    create_access_token,
    hash_password,
    password_needs_rehash,
    verify_password,
)
from app.db.uow import UnitOfWork
from app.modules.auth.model import User
from app.modules.auth.repository import UserRepository
from app.modules.auth.schema import (
    AuthData,
    LoginRequest,
    RegisterRequest,
    UserPublic,
)


@lru_cache
def get_dummy_password_hash() -> str:
    """降低不存在账号与错误密码之间的时间差异。"""
    return hash_password(secrets.token_urlsafe(32))


class AuthService:
    """注册与登录业务服务。"""

    def __init__(self, session: Session) -> None:
        self.session = session
        self.repository = UserRepository(session)

    @staticmethod
    def build_auth_data(user: User) -> AuthData:
        settings = get_settings()

        return AuthData(
            access_token=create_access_token(user.id),
            expires_in=(settings.jwt_access_token_expire_minutes * 60),
            user=UserPublic.from_user(user),
        )

    def register(self, payload: RegisterRequest) -> AuthData:
        """注册普通用户。"""

        try:
            with UnitOfWork(self.session) as uow:
                if self.repository.get_by_username(payload.username):
                    raise AppError(
                        code="CONFLICT",
                        status_code=409,
                        message="用户名已存在",
                    )

                if self.repository.get_by_phone(payload.phone):
                    raise AppError(
                        code="CONFLICT",
                        status_code=409,
                        message="手机号已被注册",
                    )

                user = self.repository.create(
                    username=payload.username,
                    nickname=payload.nickname,
                    phone=payload.phone,
                    password_hash=hash_password(payload.password.get_secret_value()),
                )

                uow.flush()

                # 加载数据库生成的主键及默认值
                self.session.refresh(user)

                result = self.build_auth_data(user)

        except IntegrityError as exc:
            # MySQL 1062：唯一键冲突
            if getattr(exc.orig, "args", (None,))[0] == 1062:
                raise AppError(
                    code="CONFLICT",
                    status_code=409,
                    message="用户名或手机号已存在",
                ) from None

            raise

        return result

    def login(self, payload: LoginRequest) -> AuthData:
        """验证账号密码并签发 JWT。"""

        user = self.repository.get_by_username(payload.username)

        password = payload.password.get_secret_value()

        stored_hash = user.password_hash if user is not None else get_dummy_password_hash()

        password_valid = verify_password(
            password,
            stored_hash,
        )

        if user is None or not password_valid:
            raise AppError(
                code="UNAUTHENTICATED",
                status_code=401,
                message="用户名或密码错误",
            )

        if not user.is_active:
            raise AppError(
                code="FORBIDDEN",
                status_code=403,
                message="账号已被封禁",
            )

        # 密码哈希参数发生变化时自动升级
        if password_needs_rehash(user.password_hash):
            with UnitOfWork(self.session):
                user.password_hash = hash_password(password)

        return self.build_auth_data(user)
