from unittest.mock import MagicMock

import pytest
from sqlalchemy.orm import Session

from app.db.uow import UnitOfWork


def test_uow_commit_on_success():
    """正常退出时提交事务。"""
    session = MagicMock(spec=Session)

    with UnitOfWork(session):
        pass

    session.commit.assert_called_once()
    session.rollback.assert_not_called()


def test_uow_rollback_on_exception():
    """业务异常时回滚事务。"""
    session = MagicMock(spec=Session)

    with pytest.raises(ValueError):
        with UnitOfWork(session):
            raise ValueError("Business error")

    session.commit.assert_not_called()
    session.rollback.assert_called_once()


def test_uow_rollback_on_commit_failure():
    """提交失败时回滚事务。"""
    session = MagicMock(spec=Session)
    session.commit.side_effect = RuntimeError("Commit failed")

    with pytest.raises(RuntimeError):
        with UnitOfWork(session):
            pass

    session.commit.assert_called_once()
    session.rollback.assert_called_once()


def test_uow_flush():
    """Flush 不应提前提交事务。"""
    session = MagicMock(spec=Session)

    uow = UnitOfWork(session)
    uow.flush()

    session.flush.assert_called_once()
    session.commit.assert_not_called()


def test_uow_does_not_close_session():
    """Session 生命周期由外部依赖管理。"""
    session = MagicMock(spec=Session)

    with UnitOfWork(session):
        pass

    session.close.assert_not_called()
