from collections.abc import Generator
from functools import lru_cache

from sqlalchemy.orm import Session, sessionmaker

from app.db.engine import get_engine


@lru_cache
def get_session_factory() -> sessionmaker[Session]:
    """获取统一的数据库 Session 工厂。"""

    return sessionmaker(
        bind=get_engine(),
        class_=Session,
        autoflush=False,
        expire_on_commit=False,
    )


def get_db() -> Generator[Session, None, None]:
    """为每个请求提供独立的数据库会话。"""

    factory = get_session_factory()
    db = factory()

    try:
        yield db

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()
