from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.auth.model import User


class UserRepository:
    """统一用户数据访问层。"""

    def __init__(self, session: Session) -> None:
        self.session = session

    def get_by_id(self, user_id: int) -> User | None:
        return self.session.get(User, user_id)

    def get_by_username(self, username: str) -> User | None:
        statement = select(User).where(User.username == username)

        return self.session.scalar(statement)

    def get_by_phone(self, phone: str) -> User | None:
        statement = select(User).where(User.phone == phone)

        return self.session.scalar(statement)

    def create(
        self,
        *,
        username: str,
        nickname: str,
        phone: str,
        password_hash: str,
    ) -> User:
        user = User(
            username=username,
            nickname=nickname,
            phone=phone,
            password_hash=password_hash,
            role="user",
            is_active=True,
        )

        self.session.add(user)

        return user
