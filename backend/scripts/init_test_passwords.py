from getpass import getpass

from sqlalchemy import select

from app.core.config import get_settings
from app.core.security import hash_password
from app.db.engine import get_engine
from app.db.session import get_session_factory
from app.db.uow import UnitOfWork
from app.modules.auth.model import User

TEST_ACCOUNTS = {
    1: "admin01",
    2: "lin_stu",
    3: "zhou_stu",
    4: "chen_stu",
    5: "spam_usr",
}


def main() -> None:
    settings = get_settings()
    engine = get_engine()

    # 防止误操作生产数据库
    if (
        settings.app_env != "development"
        or engine.url.host not in {"localhost", "127.0.0.1"}
        or engine.url.database != "campus_trading_platform"
    ):
        raise RuntimeError("仅允许初始化本地开发数据库")

    password = getpass("请输入测试账号密码: ")
    confirm = getpass("请再次输入密码: ")

    if password != confirm:
        raise ValueError("两次输入的密码不一致")

    if not 8 <= len(password) <= 64:
        raise ValueError("密码长度必须为 8 至 64 个字符")

    updated = []
    skipped = []

    with get_session_factory()() as db:
        with UnitOfWork(db):
            users = db.scalars(select(User).where(User.id.in_(TEST_ACCOUNTS))).all()

            actual = {user.id: user.username for user in users}

            if actual != TEST_ACCOUNTS:
                raise RuntimeError("测试账号与预期不一致，停止初始化")

            for user in users:
                if "PLACEHOLDER_HASH_" not in user.password_hash:
                    skipped.append(user.username)
                    continue

                user.password_hash = hash_password(password)
                updated.append(user.username)

    for username in updated:
        print(f"[OK] {username}: 密码初始化成功")

    for username in skipped:
        print(f"[SKIP] {username}: 已存在非占位密码")

    print(f"完成：更新 {len(updated)} 个，跳过 {len(skipped)} 个")


if __name__ == "__main__":
    main()
