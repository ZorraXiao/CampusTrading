import os
import secrets
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.engine import get_engine
from app.db.session import get_db
from app.main import app

pytestmark = pytest.mark.skipif(
    os.getenv("RUN_MYSQL_INTEGRATION") != "1",
    reason="需要显式启用 MySQL 集成测试",
)


@pytest.fixture
def client():
    settings = get_settings()
    engine = get_engine()

    # 防止在生产环境中执行测试
    if (
        settings.app_env != "development"
        or engine.url.host not in {"localhost", "127.0.0.1"}
        or engine.url.database != "campus_trading_platform"
    ):
        pytest.fail("仅允许在本地开发数据库执行集成测试")

    with engine.connect() as connection:
        transaction = connection.begin()

        def override_get_db():
            with Session(
                bind=connection,
                join_transaction_mode="create_savepoint",
                expire_on_commit=False,
                autoflush=False,
            ) as session:
                yield session

        app.dependency_overrides[get_db] = override_get_db

        try:
            with TestClient(app) as test_client:
                yield test_client, connection

        finally:
            app.dependency_overrides.pop(get_db, None)

            if transaction.is_active:
                transaction.rollback()


@pytest.fixture
def account():
    """为每次测试生成独立测试账号。"""
    return {
        "username": f"test_{uuid4().hex[:16]}",
        "nickname": "自动化测试用户",
        "phone": f"139{secrets.randbelow(10**8):08d}",
        "password": "IntegrationTest123!",
    }


def register_user(http, account):
    response = http.post(
        "/api/v1/auth/register",
        json=account,
    )

    assert response.status_code == 201, response.text

    return response.json()["data"]


def auth_headers(data):
    return {"Authorization": f"Bearer {data['access_token']}"}


def test_register_and_login(client, account):
    http, _ = client

    registered = register_user(http, account)

    response = http.post(
        "/api/v1/auth/login",
        json={
            "username": account["username"],
            "password": account["password"],
        },
    )

    assert response.status_code == 200

    data = response.json()["data"]

    assert data["user"]["id"] == registered["user"]["id"]
    assert data["user"]["role"] == "user"
    assert data["token_type"] == "bearer"
    assert data["access_token"]
    assert "password_hash" not in data["user"]


def test_password_is_hashed(client, account):
    http, connection = client

    data = register_user(http, account)

    password_hash = connection.execute(
        text("SELECT password_hash FROM users WHERE id = :user_id"),
        {"user_id": int(data["user"]["id"])},
    ).scalar_one()

    assert password_hash != account["password"]
    assert password_hash.startswith("$argon2id$")


def test_duplicate_username(client, account):
    http, _ = client

    register_user(http, account)

    response = http.post(
        "/api/v1/auth/register",
        json=account,
    )

    assert response.status_code == 409


def test_duplicate_phone(client, account):
    http, _ = client

    register_user(http, account)

    another_account = {
        **account,
        "username": f"test_{uuid4().hex[:16]}",
    }

    response = http.post(
        "/api/v1/auth/register",
        json=another_account,
    )

    assert response.status_code == 409


def test_wrong_password(client, account):
    http, _ = client

    register_user(http, account)

    response = http.post(
        "/api/v1/auth/login",
        json={
            "username": account["username"],
            "password": "WrongPassword123!",
        },
    )

    assert response.status_code == 401


def test_get_profile(client, account):
    http, _ = client

    data = register_user(http, account)

    response = http.get(
        "/api/v1/users/me",
        headers=auth_headers(data),
    )

    assert response.status_code == 200

    user = response.json()["data"]

    assert user["username"] == account["username"]
    assert user["nickname"] == account["nickname"]
    assert user["phone"] == account["phone"]


def test_update_profile(client, account):
    http, _ = client

    data = register_user(http, account)
    headers = auth_headers(data)

    response = http.patch(
        "/api/v1/users/me",
        headers=headers,
        json={"nickname": "修改后的昵称"},
    )

    assert response.status_code == 200

    response = http.get(
        "/api/v1/users/me",
        headers=headers,
    )

    assert response.status_code == 200
    assert response.json()["data"]["nickname"] == "修改后的昵称"


def test_missing_token(client):
    http, _ = client

    response = http.get("/api/v1/users/me")

    assert response.status_code == 401


def test_invalid_token(client):
    http, _ = client

    response = http.get(
        "/api/v1/users/me",
        headers={"Authorization": "Bearer invalid-token"},
    )

    assert response.status_code == 401


def test_cannot_modify_role(client, account):
    http, _ = client

    data = register_user(http, account)

    response = http.patch(
        "/api/v1/users/me",
        headers=auth_headers(data),
        json={"role": "admin"},
    )

    assert response.status_code == 422


def test_empty_profile_update(client, account):
    http, _ = client

    data = register_user(http, account)

    response = http.patch(
        "/api/v1/users/me",
        headers=auth_headers(data),
        json={},
    )

    assert response.status_code == 422


def test_banned_user_token_rejected(client, account):
    http, connection = client

    data = register_user(http, account)

    # 模拟管理员封禁用户
    connection.execute(
        text(
            "UPDATE users SET "
            "is_active = 0, "
            "banned_at = UTC_TIMESTAMP(3), "
            "banned_reason = 'integration test' "
            "WHERE id = :user_id"
        ),
        {"user_id": int(data["user"]["id"])},
    )

    response = http.get(
        "/api/v1/users/me",
        headers=auth_headers(data),
    )

    assert response.status_code == 403


def test_banned_user_login_rejected(client, account):
    http, connection = client

    data = register_user(http, account)

    connection.execute(
        text(
            "UPDATE users SET "
            "is_active = 0, "
            "banned_at = UTC_TIMESTAMP(3), "
            "banned_reason = 'integration test' "
            "WHERE id = :user_id"
        ),
        {"user_id": int(data["user"]["id"])},
    )

    response = http.post(
        "/api/v1/auth/login",
        json={
            "username": account["username"],
            "password": account["password"],
        },
    )

    assert response.status_code == 403
