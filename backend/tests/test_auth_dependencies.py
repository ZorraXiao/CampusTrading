from unittest.mock import MagicMock

import pytest
from fastapi import HTTPException

from app.core.dependencies import (
    get_current_user,
    require_admin,
)
from app.modules.auth.model import User


def test_current_user_authenticated():
    user = MagicMock(spec=User)

    assert get_current_user(user) is user


def test_current_user_unauthenticated():
    with pytest.raises(HTTPException) as exc:
        get_current_user(None)

    assert exc.value.status_code == 401


def test_admin_permission_allowed():
    user = MagicMock(spec=User)
    user.role = "admin"

    assert require_admin(user) is user


def test_admin_permission_denied():
    user = MagicMock(spec=User)
    user.role = "user"

    with pytest.raises(HTTPException) as exc:
        require_admin(user)

    assert exc.value.status_code == 403
