"""Opt-in MySQL integration tests using the existing rollback fixture."""

import os
import secrets
from uuid import uuid4

import pytest
from sqlalchemy import text

from app.core.security import create_access_token
from app.modules.admin.repository import AdminRepository
from tests.test_auth_integration import client as client

pytestmark = pytest.mark.skipif(
    os.getenv("RUN_MYSQL_INTEGRATION") != "1",
    reason="需要显式启用 MySQL 集成测试",
)


def admin_headers():
    # Test-only token. The existing authentication dependency still checks
    # the real seeded admin user and its current role/status.
    return {"Authorization": f"Bearer {create_access_token(1)}"}


def register(http):
    response = http.post(
        "/api/v1/auth/register",
        json={
            "username": f"admin_test_{uuid4().hex[:16]}",
            "nickname": "管理员联调测试",
            "phone": f"139{secrets.randbelow(10**8):08d}",
            "password": "IntegrationTest123!",
        },
    )
    assert response.status_code == 201, response.text
    return response.json()["data"]


def test_mysql_admin_permissions(client):
    http, _ = client
    user = register(http)
    for path in ("users", "products", "lost-found", "errands"):
        url = f"/api/v1/admin/{path}"
        assert http.get(url).status_code == 401
        assert (
            http.get(url, headers={"Authorization": f"Bearer {user['access_token']}"}).status_code
            == 403
        )
        response = http.get(url, headers=admin_headers())
        assert response.status_code == 200, response.text


def test_mysql_ban_unban(client):
    http, conn = client
    user = register(http)
    user_id = int(user["user"]["id"])
    url = f"/api/v1/admin/users/{user_id}/status"
    user_headers = {"Authorization": f"Bearer {user['access_token']}"}
    response = http.patch(
        url, headers=admin_headers(), json={"is_active": False, "reason": "integration ban"}
    )
    assert response.status_code == 200, response.text
    assert http.get("/api/v1/users/me", headers=user_headers).status_code == 403
    response = http.patch(
        url, headers=admin_headers(), json={"is_active": True, "reason": "integration unban"}
    )
    assert response.status_code == 200, response.text
    assert http.get("/api/v1/users/me", headers=user_headers).status_code == 200
    actions = (
        conn.execute(
            text(
                "SELECT action FROM admin_audit_logs WHERE target_type='user' AND target_id=:id ORDER BY id"
            ),
            {"id": user_id},
        )
        .scalars()
        .all()
    )
    assert actions == ["ban_user", "unban_user"]


# Static SQL only; these table identifiers are not taken from an HTTP request.
@pytest.mark.parametrize(
    "path,target_type,selection",
    [
        (
            "products",
            "product",
            "SELECT id,status FROM products WHERE is_deleted=0 AND moderation_status='normal' ORDER BY id LIMIT 1",
        ),
        (
            "lost-found",
            "lost_found",
            "SELECT id,status FROM lost_found_items WHERE is_deleted=0 AND moderation_status='normal' ORDER BY id LIMIT 1",
        ),
        (
            "errands",
            "errand",
            "SELECT id,status FROM errands WHERE is_deleted=0 AND moderation_status='normal' AND status IN ('pending','completed') ORDER BY id LIMIT 1",
        ),
    ],
)
def test_mysql_moderation(client, path, target_type, selection):
    http, conn = client
    original = conn.execute(text(selection)).one_or_none()
    assert original is not None, "需要一条正常、未删除的开发测试记录"
    item_id, status = original
    url = f"/api/v1/admin/{path}/{item_id}/status"
    before_count = conn.execute(
        text("SELECT COUNT(*) FROM admin_audit_logs WHERE target_type=:kind AND target_id=:id"),
        {"kind": target_type, "id": item_id},
    ).scalar_one()
    for action, expected in [
        ("take_down", "taken_down"),
        ("restore", "normal"),
        ("soft_delete", "normal"),
    ]:
        response = http.patch(
            url,
            headers=admin_headers(),
            json={"action": action, "reason": "integration moderation"},
        )
        assert response.status_code == 200, response.text
        data = response.json()["data"]
        assert data["status"] == status
        assert data["moderation_status"] == expected
    assert data["is_deleted"] is True
    after_count = conn.execute(
        text("SELECT COUNT(*) FROM admin_audit_logs WHERE target_type=:kind AND target_id=:id"),
        {"kind": target_type, "id": item_id},
    ).scalar_one()
    assert after_count - before_count == 3


def test_mysql_audit_failure_atomicity(client, monkeypatch):
    http, conn = client
    user = register(http)
    user_id = int(user["user"]["id"])
    original = AdminRepository.add_audit

    def fail_after_insert(self, **kwargs):
        original(self, **kwargs)
        raise RuntimeError("simulated failure after audit insert")

    monkeypatch.setattr(AdminRepository, "add_audit", fail_after_insert)
    with pytest.raises(RuntimeError, match="simulated failure"):
        http.patch(
            f"/api/v1/admin/users/{user_id}/status",
            headers=admin_headers(),
            json={"is_active": False, "reason": "integration rollback"},
        )
    assert (
        conn.execute(text("SELECT is_active FROM users WHERE id=:id"), {"id": user_id}).scalar_one()
        == 1
    )
    assert (
        conn.execute(
            text(
                "SELECT COUNT(*) FROM admin_audit_logs WHERE target_type='user' AND target_id=:id"
            ),
            {"id": user_id},
        ).scalar_one()
        == 0
    )
