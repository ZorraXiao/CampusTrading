"""Isolated HTTP/DB regression tests; never touch the development MySQL database."""

import json
from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.core import security
from app.core.exceptions import register_exception_handlers
from app.db.session import get_db
from app.modules.admin.repository import AdminRepository
from app.modules.admin.router import router


@pytest.fixture
def environment(monkeypatch):
    monkeypatch.setattr(
        security,
        "get_settings",
        lambda: SimpleNamespace(
            jwt_secret_key=SecretStr("test-only-" + "a" * 64),
            jwt_access_token_expire_minutes=120,
        ),
    )
    engine = create_engine(
        "sqlite+pysqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False}
    )
    common = """id INTEGER PRIMARY KEY, status TEXT NOT NULL,
        moderation_status TEXT NOT NULL DEFAULT 'normal', taken_down_reason TEXT,
        taken_down_at DATETIME, is_deleted BOOLEAN NOT NULL DEFAULT 0,
        deleted_at DATETIME, deleted_by INTEGER,
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP, updated_at DATETIME DEFAULT CURRENT_TIMESTAMP"""
    with engine.begin() as conn:
        conn.exec_driver_sql("""CREATE TABLE users (
            id INTEGER PRIMARY KEY, username TEXT NOT NULL, password_hash TEXT NOT NULL,
            nickname TEXT NOT NULL, phone TEXT NOT NULL, avatar_url TEXT NOT NULL DEFAULT '/avatar.png',
            role TEXT NOT NULL, is_active BOOLEAN NOT NULL DEFAULT 1,
            banned_at DATETIME, banned_reason TEXT,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP, updated_at DATETIME DEFAULT CURRENT_TIMESTAMP)""")
        conn.exec_driver_sql("""INSERT INTO users (id, username, password_hash, nickname, phone, role, is_active)
            VALUES (1,'admin','not-returned','Admin','13900000001','admin',1),
                   (2,'student','not-returned','Student','13900000002','user',1),
                   (3,'admin2','not-returned','Admin2','13900000003','admin',1),
                   (4,'banned','not-returned','Banned','13900000004','user',0)""")
        conn.exec_driver_sql(
            f"CREATE TABLE products ({common}, seller_id INTEGER, title TEXT, price_cents INTEGER, category_id INTEGER, description TEXT)"
        )
        conn.exec_driver_sql(
            f"CREATE TABLE lost_found_items ({common}, publisher_id INTEGER, item_type TEXT, item_name TEXT, location TEXT, description TEXT)"
        )
        conn.exec_driver_sql(
            f"CREATE TABLE errands ({common}, publisher_id INTEGER, accepter_id INTEGER, start_location TEXT, end_location TEXT, fee_cents INTEGER, item_desc TEXT)"
        )
        conn.exec_driver_sql(
            "INSERT INTO products (id,status,seller_id,title,price_cents,category_id,description) VALUES (101,'on_sale',2,'Book',2500,1,'Book description')"
        )
        conn.exec_driver_sql(
            "INSERT INTO lost_found_items (id,status,publisher_id,item_type,item_name,location,description) VALUES (201,'searching',2,'lost','Keys','Library','Key description')"
        )
        conn.exec_driver_sql(
            "INSERT INTO errands (id,status,publisher_id,accepter_id,start_location,end_location,fee_cents,item_desc) VALUES (301,'pending',2,NULL,'A','B',500,'Parcel'), (302,'in_progress',2,3,'A','B',500,'Active parcel')"
        )
        conn.exec_driver_sql("""CREATE TABLE admin_audit_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT, admin_id INTEGER NOT NULL,
            target_type TEXT NOT NULL, target_id INTEGER NOT NULL, action TEXT NOT NULL,
            before_snapshot JSON, after_snapshot JSON, reason TEXT, client_ip TEXT,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP)""")
    app = FastAPI()
    register_exception_handlers(app)
    app.include_router(router, prefix="/api/v1/admin")

    def override_db():
        with Session(engine, expire_on_commit=False, autoflush=False) as db:
            yield db

    app.dependency_overrides[get_db] = override_db
    try:
        with TestClient(app, raise_server_exceptions=False) as client:
            yield client, engine
    finally:
        engine.dispose()


def headers(user_id=1):
    return {"Authorization": f"Bearer {security.create_access_token(user_id)}"}


def audit(engine):
    with engine.connect() as conn:
        return conn.execute(text("SELECT * FROM admin_audit_logs ORDER BY id")).mappings().all()


@pytest.mark.parametrize("path", ["users", "products", "lost-found", "errands"])
def test_permissions(environment, path):
    http, _ = environment
    url = f"/api/v1/admin/{path}"
    assert http.get(url).status_code == 401
    assert http.get(url, headers=headers(2)).status_code == 403
    assert http.get(url, headers=headers(4)).status_code == 403
    assert http.get(url, headers=headers()).status_code == 200


def test_users_search_and_detail(environment):
    http, _ = environment
    response = http.get(
        "/api/v1/admin/users?keyword=Student&page_size=1&role=user", headers=headers()
    )
    assert response.status_code == 200, response.text
    page = response.json()["data"]
    assert page["total"] == 1 and page["items"][0]["id"] == "2"
    assert "password_hash" not in page["items"][0]
    detail = http.get("/api/v1/admin/users/2", headers=headers())
    assert detail.status_code == 200
    assert "password_hash" not in detail.json()["data"]
    assert http.get("/api/v1/admin/users/999", headers=headers()).status_code == 404


def test_ban_unban_audit(environment):
    http, engine = environment
    url = "/api/v1/admin/users/2/status"
    response = http.patch(url, headers=headers(), json={"is_active": False, "reason": "test ban"})
    assert response.status_code == 200, response.text
    assert response.json()["data"]["is_active"] is False
    assert response.json()["data"]["banned_at"] is not None
    assert (
        http.patch(
            url, headers=headers(), json={"is_active": False, "reason": "repeat"}
        ).status_code
        == 409
    )
    response = http.patch(url, headers=headers(), json={"is_active": True, "reason": "test unban"})
    assert response.status_code == 200, response.text
    assert response.json()["data"]["banned_at"] is None
    assert response.json()["data"]["banned_reason"] is None
    rows = audit(engine)
    assert [row["action"] for row in rows] == ["ban_user", "unban_user"]
    before = json.loads(rows[0]["before_snapshot"])
    after = json.loads(rows[0]["after_snapshot"])
    assert before["is_active"] and not after["is_active"]
    assert "password_hash" not in before and "phone" not in before


@pytest.mark.parametrize("target", [1, 3])
def test_no_admin_lockout(environment, target):
    http, engine = environment
    response = http.patch(
        f"/api/v1/admin/users/{target}/status",
        headers=headers(),
        json={"is_active": False, "reason": "test"},
    )
    assert response.status_code == 403
    assert audit(engine) == []


@pytest.mark.parametrize(
    "path,item_id,status",
    [("products", 101, "on_sale"), ("lost-found", 201, "searching"), ("errands", 301, "pending")],
)
def test_moderation_and_soft_delete(environment, path, item_id, status):
    http, engine = environment
    url = f"/api/v1/admin/{path}/{item_id}"
    response = http.get(url, headers=headers())
    assert response.status_code == 200, response.text
    assert response.json()["data"]["id"] == str(item_id)
    for action, expected in [
        ("take_down", "taken_down"),
        ("restore", "normal"),
        ("soft_delete", "normal"),
    ]:
        response = http.patch(
            url + "/status", headers=headers(), json={"action": action, "reason": "test moderation"}
        )
        assert response.status_code == 200, response.text
        data = response.json()["data"]
        assert data["status"] == status
        assert data["moderation_status"] == expected
    assert data["is_deleted"] is True and data["deleted_by"] == "1"
    assert (
        http.patch(
            url + "/status", headers=headers(), json={"action": "restore", "reason": "test"}
        ).status_code
        == 409
    )
    page = http.get(f"/api/v1/admin/{path}", headers=headers()).json()["data"]
    assert all(row["id"] != str(item_id) for row in page["items"])
    page = http.get(f"/api/v1/admin/{path}?include_deleted=true", headers=headers()).json()["data"]
    assert any(row["id"] == str(item_id) and row["is_deleted"] for row in page["items"])
    assert [row["action"] for row in audit(engine)] == ["take_down", "restore", "soft_delete"]


def test_active_errand_not_interrupted(environment):
    http, engine = environment
    for action in ("take_down", "soft_delete"):
        response = http.patch(
            "/api/v1/admin/errands/302/status",
            headers=headers(),
            json={"action": action, "reason": "test"},
        )
        assert response.status_code == 409
    assert audit(engine) == []


def test_invalid_input(environment):
    http, _ = environment
    url = "/api/v1/admin/products/101/status"
    assert (
        http.patch(url, headers=headers(), json={"action": "drop", "reason": "test"}).status_code
        == 422
    )
    assert (
        http.patch(url, headers=headers(), json={"action": "take_down", "reason": "  "}).status_code
        == 422
    )
    assert http.get("/api/v1/admin/products?page_size=101", headers=headers()).status_code == 422
    assert http.get("/api/v1/admin/products/0", headers=headers()).status_code == 422


def test_audit_failure_rolls_back_business_change(environment, monkeypatch):
    http, engine = environment

    def fail(*args, **kwargs):
        raise RuntimeError("simulated audit insert failure")

    monkeypatch.setattr(AdminRepository, "add_audit", fail)
    response = http.patch(
        "/api/v1/admin/users/2/status",
        headers=headers(),
        json={"is_active": False, "reason": "test rollback"},
    )
    assert response.status_code == 500
    assert http.get("/api/v1/admin/users/2", headers=headers()).json()["data"]["is_active"] is True
    assert audit(engine) == []
