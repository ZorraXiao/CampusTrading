from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import AppError
from app.db.uow import UnitOfWork
from app.modules.auth.model import User
from app.modules.auth.repository import UserRepository
from app.modules.auth.schema import UserPublic
from app.modules.user.schema import UserUpdateRequest


class UserService:
    """个人资料业务服务。"""

    def __init__(self, session: Session) -> None:
        self.session = session
        self.repository = UserRepository(session)

    def get_profile(self, user: User) -> UserPublic:
        """获取当前用户资料。"""
        return UserPublic.from_user(user)

    def update_profile(
        self,
        user: User,
        payload: UserUpdateRequest,
    ) -> UserPublic:
        """修改当前用户资料。"""

        try:
            with UnitOfWork(self.session) as uow:
                if payload.phone is not None:
                    existing = self.repository.get_by_phone(payload.phone)

                    if existing is not None and existing.id != user.id:
                        raise AppError(
                            code="CONFLICT",
                            status_code=409,
                            message="手机号已被其他用户使用",
                        )

                    user.phone = payload.phone

                if payload.nickname is not None:
                    user.nickname = payload.nickname

                uow.flush()
                self.session.refresh(user)

                result = UserPublic.from_user(user)

        except IntegrityError as exc:
            if getattr(exc.orig, "args", (None,))[0] == 1062:
                raise AppError(
                    code="CONFLICT",
                    status_code=409,
                    message="手机号已被使用",
                ) from None

            raise

        return result
