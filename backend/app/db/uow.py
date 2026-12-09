from types import TracebackType

from sqlalchemy.orm import Session


class UnitOfWork:
    """统一事务工作单元。"""

    def __init__(self, session: Session) -> None:
        self.session = session

    def __enter__(self) -> "UnitOfWork":
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        if exc_type is not None:
            self.rollback()
            return

        try:
            self.commit()
        except Exception:
            self.rollback()
            raise

    def commit(self) -> None:
        """提交当前事务。"""
        self.session.commit()

    def rollback(self) -> None:
        """回滚当前事务。"""
        self.session.rollback()

    def flush(self) -> None:
        """同步数据库变更，但不提交事务。"""
        self.session.flush()
