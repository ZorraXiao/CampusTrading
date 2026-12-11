import os
import secrets
from io import BytesIO
from uuid import uuid4

import pytest
from PIL import Image

from tests.test_auth_integration import auth_headers, register_user
from tests.test_auth_integration import client as client

pytestmark = pytest.mark.skipif(
    os.getenv("RUN_MYSQL_INTEGRATION") != "1",
    reason="需要显式启用 MySQL 集成测试",
)

LIST_PATH = "/api/v1/lost-found"
PERSONAL_PATH = "/api/v1/users/me/lost-found"


def login_test_user(http):
    account = {
        "username": f"lost_{uuid4().hex[:16]}",
        "nickname": "失物联调测试",
        "phone": f"139{secrets.randbelow(10**8):08d}",
        "password": "IntegrationTest123!",
    }
    registered = register_user(http, account)
    response = http.post(
        "/api/v1/auth/login",
        json={"username": account["username"], "password": account["password"]},
    )
    assert response.status_code == 200, response.text
    login = response.json()["data"]
    assert login["user"]["id"] == registered["user"]["id"]
    return login["user"]["id"], auth_headers(login)


def test_mysql_lost_found_with_shared_login_and_routes(client):
    http, _ = client
    owner_id, owner_headers = login_test_user(http)
    _, other_headers = login_test_user(http)
    payload = {
        "item_type": "found",
        "item_name": f"校园卡 {uuid4().hex[:8]}",
        "location": "图书馆",
        "contact_info": "联调测试联系方式",
        "description": "拾到校园卡",
    }
    with BytesIO() as buffer:
        Image.new("RGB", (1, 1)).save(buffer, format="PNG")
        photo = buffer.getvalue()

    assert http.post(LIST_PATH, json=payload).status_code == 401
    published = http.post(
        f"{LIST_PATH}/with-image",
        headers=owner_headers,
        data=payload,
        files={"image": ("card.png", photo, "image/png")},
    )
    assert published.status_code == 201, published.text
    item = published.json()["data"]
    assert item["publisher_id"] == owner_id
    item_id = item["id"]
    detail = f"{LIST_PATH}/{item_id}"
    personal = f"{PERSONAL_PATH}/{item_id}"

    listing = http.get(LIST_PATH, params={"keyword": payload["item_name"]})
    assert listing.status_code == 200
    assert [row["id"] for row in listing.json()["data"]["items"]] == [item_id]
    assert http.get(item["image_url"]).content == photo
    assert http.get(detail).json()["data"]["contact_info"] is None
    assert (
        http.get(detail, headers=other_headers).json()["data"]["contact_info"]
        == payload["contact_info"]
    )
    assert http.get(detail, headers={"Authorization": "Bearer invalid-token"}).status_code == 401
    assert http.get(personal, headers=owner_headers).status_code == 200
    assert http.get(personal, headers=other_headers).status_code == 403

    edit = {"location": "图书馆二楼"}
    assert http.patch(detail, headers=other_headers, json=edit).status_code == 403
    assert http.patch(f"{detail}/resolve", headers=other_headers).status_code == 403
    assert http.patch(detail, headers=owner_headers, json=edit).status_code == 200
    assert http.get(detail).json()["data"]["location"] == edit["location"]
    assert http.patch(f"{detail}/resolve", headers=owner_headers).status_code == 200
    assert http.patch(f"{detail}/resolve", headers=owner_headers).status_code == 409
    assert http.patch(detail, headers=owner_headers, json=edit).status_code == 409
    resolved = http.get(detail, headers=owner_headers).json()["data"]
    assert resolved["status"] == "resolved"
    assert resolved["contact_info"] is None
