"""跑腿模块的数据库连接。

为避免改动成员 7 维护的 ``app/core/config.py``，这里直接读取环境变量
``DATABASE_URL``，默认值与 ``db/.env.example`` 中的本地开发配置一致。
建连后强制会话时区为 UTC，保证 ``DATETIME(3)`` 的读写一致。
"""

import os
from collections.abc import Generator

from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker

DEFAULT_DATABASE_URL = (
    "mysql+pymysql://campus_app:campus_dev_123456@127.0.0.1:3306/"
    "campus_trading_platform?charset=utf8mb4"
)

DATABASE_URL = os.getenv("DATABASE_URL", DEFAULT_DATABASE_URL)

engine = create_engine(
    DATABASE_URL,
    pool_pre_ping=True,
    pool_recycle=1800,
    future=True,
)

if engine.dialect.name == "mysql":

    @event.listens_for(engine, "connect")
    def _set_utc_timezone(dbapi_connection, _connection_record) -> None:
        with dbapi_connection.cursor() as cursor:
            cursor.execute("SET time_zone = '+00:00'")


SessionLocal = sessionmaker(bind=engine, autoflush=False, future=True)


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
