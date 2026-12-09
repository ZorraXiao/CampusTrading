from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from io import BytesIO
from threading import Barrier
from typing import Annotated

import pytest
from fastapi import Depends, FastAPI, HTTPException
from fastapi.security import HTTPAuthorizationCredentials
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import BigInteger, Column, MetaData, String, Table, create_engine
from sqlalchemy.orm import Session

from app.core.dependencies import bearer_scheme, get_optional_user
from app.core.exceptions import register_exception_handlers
from app.db.session import get_db
from app.main import app as main_app
from app.modules.auth.model import User
from app.modules.lost_found import image_upload, service
from app.modules.lost_found.model import lost_found_items
from app.modules.lost_found.router import personal_router, router

LIST_PATH = "/api/v1/lost-found"
PERSONAL_PATH = "/api/v1/users/me/lost-found"
LARGE_ID = 9_007_199_254_740_993
OWNER = {"Authorization": "Bearer test-owner"}
OTHER_USER = {"Authorization": "Bearer test-other"}
GOOD_PAYLOAD = {
    "item_type": "found",
    "item_name": " 校园卡测试 ",
    "location": "图书馆",
    "contact_info": "contact-test",
    "description": "用于测试真实写入和查询。",
}


def create_test_app():
    app = FastAPI()
    register_exception_handlers(app)
    app.include_router(router, prefix=LIST_PATH)
    app.include_router(personal_router, prefix=PERSONAL_PATH)
    return app


@pytest.fixture
def lost_found_client(tmp_path):
    database = tmp_path / "test.sqlite"
    database_url = f"sqlite:///{database.as_posix()}"
    engine = create_engine(database_url)
    lost_found_items.create(engine)
    # SQLite tests only need the two columns queried by the lost-found module.
    publishers = Table(
        "users",
        MetaData(),
        Column("id", BigInteger, primary_key=True),
        Column("nickname", String(32), nullable=False),
    )
    publishers.create(engine)
    now = datetime(2026, 11, 21, 11, 0, 0)
    common = {
        "publisher_id": LARGE_ID,
        "item_type": "found",
        "item_name": "校园一卡通",
        "location": "图书馆二楼自习区",
        "contact_info": "private-contact",
        "description": "在北窗桌上拾到，带透明卡套。",
        "status": "unclaimed",
        "resolved_at": None,
        "created_at": now,
        "updated_at": now,
        "moderation_status": "normal",
        "taken_down_reason": None,
        "is_deleted": False,
    }
    with engine.begin() as connection:
        connection.execute(
            publishers.insert(),
            [{"id": LARGE_ID, "nickname": "周同学"}, {"id": 2, "nickname": "李同学"}],
        )
        connection.execute(
            lost_found_items.insert(),
            [
                dict(common, id=LARGE_ID),
                dict(common, id=201, item_type="lost", item_name="雨伞_蓝%色", status="searching"),
                dict(common, id=203, status="resolved", resolved_at=now),
                dict(
                    common, id=204, moderation_status="taken_down", taken_down_reason="测试下架原因"
                ),
                dict(common, id=205, is_deleted=True),
                dict(common, id=206, publisher_id=2, item_name="另一位同学的信息"),
            ],
        )

    def get_test_session():
        with Session(engine) as session:
            yield session

    def get_test_user(
        credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
    ) -> User | None:
        if credentials is None:
            return None
        match credentials.credentials:
            case "test-owner":
                return User(id=LARGE_ID)
            case "test-other":
                return User(id=2)
            case _:
                raise HTTPException(
                    401, "Invalid test token", headers={"WWW-Authenticate": "Bearer"}
                )

    app = create_test_app()
    app.dependency_overrides[get_db] = get_test_session
    app.dependency_overrides[get_optional_user] = get_test_user
    try:
        with TestClient(app) as client:
            yield client
    finally:
        engine.dispose()


def test_main_app_mounts_public_and_personal_lost_found_routers():
    with TestClient(main_app) as client:
        paths = client.get("/openapi.json").json()["paths"]
    assert {"get", "post"} <= paths[LIST_PATH].keys()
    assert "post" in paths[f"{LIST_PATH}/with-image"]
    assert "patch" in paths[f"{LIST_PATH}/{{item_id}}/resolve"]
    assert "get" in paths[PERSONAL_PATH]
    assert "get" in paths[f"{PERSONAL_PATH}/{{item_id}}"]


def test_list_paginates_and_uses_id_to_break_equal_timestamps(lost_found_client):
    response = lost_found_client.get(LIST_PATH, params={"page": 2, "page_size": 1, "item_type": ""})
    assert response.status_code == 200
    body = response.json()
    assert body["code"] == "SUCCESS"
    data = body["data"]
    assert (data["total"], data["page"], data["page_size"]) == (4, 2, 1)
    assert [item["id"] for item in data["items"]] == ["206"]


def test_search_filters_by_type_status_and_description(lost_found_client):
    response = lost_found_client.get(
        LIST_PATH, params={"keyword": " 透明卡套 ", "item_type": "found", "status": "unclaimed"}
    )
    data = response.json()["data"]
    assert response.status_code == 200
    assert (data["total"], data["page_size"]) == (2, 20)
    assert data["items"][0]["id"] == str(LARGE_ID)
    assert data["items"][0]["contact_info"] is None


def test_search_treats_sql_wildcards_as_text(lost_found_client):
    response = lost_found_client.get(LIST_PATH, params={"keyword": "_%"})
    assert response.status_code == 200
    assert response.json()["data"]["total"] == 0

    response = lost_found_client.get(LIST_PATH, params={"keyword": "_蓝%"})
    assert response.status_code == 200
    assert [item["id"] for item in response.json()["data"]["items"]] == ["201"]


@pytest.mark.parametrize("item_id", [LARGE_ID, 203])
def test_detail_preserves_string_ids_and_utc_but_hides_contacts(lost_found_client, item_id):
    response = lost_found_client.get(f"{LIST_PATH}/{item_id}")
    assert response.status_code == 200
    data = response.json()["data"]
    assert data["id"] == str(item_id)
    assert data["publisher_id"] == str(LARGE_ID)
    assert data["publisher_nickname"] == "周同学"
    assert data["created_at"] == "2026-11-21T11:00:00Z"
    assert data["contact_info"] is None
    assert "private-contact" not in response.text


@pytest.mark.parametrize("item_id", [204, 205, 999])
def test_hidden_or_unknown_items_return_the_same_404(lost_found_client, item_id):
    response = lost_found_client.get(f"{LIST_PATH}/{item_id}")
    assert response.status_code == 404
    assert response.json()["code"] == "LOST_FOUND_NOT_FOUND"


@pytest.mark.parametrize(
    "suffix",
    ["?page=0", "?page_size=101", "?item_type=other", "/0", "/1.0", "/18446744073709551616"],
)
def test_rejects_invalid_query_and_path_parameters(lost_found_client, suffix):
    response = lost_found_client.get(f"{LIST_PATH}{suffix}")
    assert response.status_code == 422
    assert response.json()["code"] == "VALIDATION_ERROR"


@pytest.mark.parametrize(
    ("method", "suffix", "body"),
    [
        ("GET", "/mine", None),
        ("POST", "", GOOD_PAYLOAD),
        ("PATCH", "/201", {}),
        ("PATCH", "/201/resolve", None),
    ],
)
def test_private_endpoints_require_authentication(lost_found_client, method, suffix, body):
    response = lost_found_client.request(method, LIST_PATH + suffix, json=body)
    assert response.status_code == 401
    assert response.headers["WWW-Authenticate"] == "Bearer"
    assert response.json()["code"] == "UNAUTHENTICATED"


@pytest.mark.parametrize(
    ("item_type", "expected_status"), [("lost", "searching"), ("found", "unclaimed")]
)
def test_publish_uses_authenticated_publisher_and_persists(
    lost_found_client, item_type, expected_status
):
    response = lost_found_client.post(
        LIST_PATH, headers=OWNER, json={**GOOD_PAYLOAD, "item_type": item_type}
    )
    assert response.status_code == 201
    data = response.json()["data"]
    assert data["publisher_id"] == str(LARGE_ID)
    assert data["status"] == expected_status
    assert data["item_name"] == "校园卡测试"
    assert data["resolved_at"] is None
    assert data["contact_info"] == "contact-test"
    detail = lost_found_client.get(f"{LIST_PATH}/{data['id']}")
    assert detail.status_code == 200
    assert detail.json()["data"]["contact_info"] is None


@pytest.mark.parametrize(
    "invalid", [{"publisher_id": 2}, {"status": "resolved"}, {"item_name": "   "}]
)
def test_publish_rejects_spoofed_identity_and_invalid_fields(lost_found_client, invalid):
    response = lost_found_client.post(LIST_PATH, headers=OWNER, json={**GOOD_PAYLOAD, **invalid})
    assert response.status_code == 422


def test_personal_list_includes_own_closed_and_moderated_records(lost_found_client):
    response = lost_found_client.get(PERSONAL_PATH, headers=OWNER)
    assert response.status_code == 200
    own = {item["id"]: item for item in response.json()["data"]["items"]}
    assert set(own) == {str(LARGE_ID), "201", "203", "204"}
    assert own["204"]["moderation_status"] == "taken_down"
    assert own["204"]["taken_down_reason"] == "测试下架原因"
    assert own["204"]["contact_info"] is None
    assert own["203"]["contact_info"] is None
    assert own["201"]["contact_info"] == "private-contact"
    other = lost_found_client.get(PERSONAL_PATH, headers=OTHER_USER).json()["data"]
    assert [item["id"] for item in other["items"]] == ["206"]


def test_personal_list_filters_owned_records_before_pagination(lost_found_client):
    response = lost_found_client.get(
        PERSONAL_PATH,
        params={"page": 2, "page_size": 1, "status": "unclaimed", "keyword": "校园一卡通"},
        headers=OWNER,
    )
    assert response.status_code == 200
    assert response.json()["data"]["total"] == 2
    assert [item["id"] for item in response.json()["data"]["items"]] == ["204"]


def test_personal_list_retains_old_path(lost_found_client):
    old = lost_found_client.get(f"{LIST_PATH}/mine", headers=OWNER)
    current = lost_found_client.get(PERSONAL_PATH, headers=OWNER)
    assert old.status_code == current.status_code == 200
    assert old.json() == current.json()


@pytest.mark.parametrize("suffix", ["", "/204"])
def test_personal_endpoints_require_login(lost_found_client, suffix):
    response = lost_found_client.get(PERSONAL_PATH + suffix)
    assert response.status_code == 401
    assert response.headers["WWW-Authenticate"] == "Bearer"


def test_personal_detail_is_private_and_respects_contact_visibility(lost_found_client):
    url = f"{PERSONAL_PATH}/204"
    owner = lost_found_client.get(url, headers=OWNER)
    assert owner.status_code == 200
    assert owner.json()["data"]["taken_down_reason"] == "测试下架原因"
    assert owner.json()["data"]["contact_info"] is None
    other = lost_found_client.get(url, headers=OTHER_USER)
    assert other.status_code == 403
    assert other.json()["data"] is None
    assert "测试下架原因" not in other.text
    assert lost_found_client.get(f"{LIST_PATH}/204", headers=OWNER).status_code == 404
    assert (
        lost_found_client.get(f"{PERSONAL_PATH}/203", headers=OWNER).json()["data"]["contact_info"]
        is None
    )


@pytest.mark.parametrize("item_id", [205, 999])
def test_personal_detail_hides_deleted_or_unknown_items(lost_found_client, item_id):
    response = lost_found_client.get(f"{PERSONAL_PATH}/{item_id}", headers=OWNER)
    assert response.status_code == 404
    assert response.json()["code"] == "LOST_FOUND_NOT_FOUND"


@pytest.mark.parametrize(
    "payload", [{"location": None}, {"item_type": "found"}, {"publisher_id": 2}]
)
def test_patch_rejects_null_and_disallowed_fields(lost_found_client, payload):
    assert (
        lost_found_client.patch(f"{LIST_PATH}/201", headers=OWNER, json=payload).status_code == 422
    )


def test_owner_can_edit_one_field_without_overwriting_other_values(lost_found_client):
    url = f"{LIST_PATH}/201"
    assert lost_found_client.patch(url, headers=OWNER, json={}).status_code == 400
    assert (
        lost_found_client.patch(url, headers=OTHER_USER, json={"location": "食堂"}).status_code
        == 403
    )
    response = lost_found_client.patch(url, headers=OWNER, json={"location": " 食堂 "})
    assert response.status_code == 200
    data = lost_found_client.get(url, headers=OTHER_USER).json()["data"]
    assert data["location"] == "食堂"
    assert data["item_name"] == "雨伞_蓝%色"
    assert data["contact_info"] == "private-contact"
    assert data["status"] == "searching"


@pytest.mark.parametrize("item_id", [201, LARGE_ID])
def test_owner_resolves_once_and_contact_is_hidden_in_every_response(lost_found_client, item_id):
    url = f"{LIST_PATH}/{item_id}"
    assert lost_found_client.patch(f"{url}/resolve", headers=OTHER_USER).status_code == 403
    resolved = lost_found_client.patch(f"{url}/resolve", headers=OWNER)
    assert resolved.status_code == 200
    data = resolved.json()["data"]
    assert data["status"] == "resolved"
    assert data["resolved_at"] == data["updated_at"]
    assert data["resolved_at"].endswith("Z")
    assert data["contact_info"] is None
    assert lost_found_client.get(url, headers=OWNER).json()["data"]["contact_info"] is None
    assert lost_found_client.patch(f"{url}/resolve", headers=OWNER).status_code == 409
    assert lost_found_client.patch(url, headers=OWNER, json={"location": "食堂"}).status_code == 409


def test_taken_down_record_cannot_be_resolved(lost_found_client):
    url = f"{LIST_PATH}/204/resolve"
    assert lost_found_client.patch(url, headers=OTHER_USER).status_code == 403
    response = lost_found_client.patch(url, headers=OWNER)
    assert response.status_code == 409
    assert response.json()["code"] == "INVALID_STATE_TRANSITION"
    assert (
        lost_found_client.get(f"{PERSONAL_PATH}/204", headers=OWNER).json()["data"]["status"]
        == "unclaimed"
    )


def test_deleted_record_cannot_be_resolved(lost_found_client):
    assert lost_found_client.patch(f"{LIST_PATH}/205/resolve", headers=OWNER).status_code == 404


def test_failed_publish_rolls_back(lost_found_client, monkeypatch):
    def fail_to_build_response(*args, **kwargs):
        raise RuntimeError("injected failure after INSERT")

    with monkeypatch.context() as mp:
        mp.setattr(service, "get_item", fail_to_build_response)
        with pytest.raises(RuntimeError, match="injected failure"):
            lost_found_client.post(LIST_PATH, headers=OWNER, json=GOOD_PAYLOAD)

    result = lost_found_client.get(LIST_PATH, params={"keyword": "校园卡测试"})
    assert result.status_code == 200
    assert result.json()["data"]["total"] == 0


def test_publish_accepts_frontend_empty_image_field(lost_found_client):
    response = lost_found_client.post(
        LIST_PATH, headers=OWNER, json={**GOOD_PAYLOAD, "image_url": None}
    )
    assert response.status_code == 201
    item = response.json()["data"]
    assert item["image_url"] is None
    detail = lost_found_client.get(f"{LIST_PATH}/{item['id']}")
    assert detail.json()["data"]["image_url"] is None


def test_json_publish_requires_file_upload_instead_of_image_url(lost_found_client):
    response = lost_found_client.post(
        LIST_PATH, headers=OWNER, json={**GOOD_PAYLOAD, "image_url": "data:image/png;base64,AQ=="}
    )
    assert response.status_code == 422
    assert response.json()["code"] == "VALIDATION_ERROR"
    assert "上传图片文件" in response.json()["message"]
    listing = lost_found_client.get(LIST_PATH, params={"keyword": "校园卡测试"})
    assert listing.json()["data"]["total"] == 0


def test_publish_photo_and_keep_it_visible_after_resolution(lost_found_client):
    with BytesIO() as buffer:
        Image.new("RGB", (8, 8), "blue").save(buffer, "PNG")
        photo = buffer.getvalue()
    response = lost_found_client.post(
        f"{LIST_PATH}/with-image",
        headers=OWNER,
        data=GOOD_PAYLOAD,
        files={"image": ("campus-card.jpg", photo, "image/jpeg")},
    )
    assert response.status_code == 201, response.text
    created = response.json()["data"]
    detail_url = f"{LIST_PATH}/{created['id']}"
    image_url = f"{detail_url}/image"
    assert created["image_url"] == image_url
    assert created["item_name"] == GOOD_PAYLOAD["item_name"].strip()
    listing = lost_found_client.get(LIST_PATH, params={"keyword": "校园卡测试"})
    assert listing.json()["data"]["items"][0]["image_url"] == image_url
    resolved = lost_found_client.patch(f"{detail_url}/resolve", headers=OWNER)
    assert resolved.json()["data"]["image_url"] == image_url
    result = lost_found_client.get(image_url)
    assert result.status_code == 200
    assert result.headers["content-type"] == "image/png"
    assert result.headers["cache-control"] == "no-store"
    assert result.content == photo


@pytest.mark.parametrize(
    ("headers", "photo", "status"),
    [({}, b"invalid", 401), (OWNER, b"invalid", 415), (OWNER, b"0" * 33, 413)],
)
def test_publish_rejects_invalid_upload_without_creating_item(
    lost_found_client, monkeypatch, headers, photo, status
):
    monkeypatch.setattr(image_upload, "MAX_FILE_BYTES", 32)
    response = lost_found_client.post(
        f"{LIST_PATH}/with-image",
        headers=headers,
        data=GOOD_PAYLOAD,
        files={"image": ("test.png", photo, "image/png")},
    )
    assert response.status_code == status
    listing = lost_found_client.get(LIST_PATH, params={"keyword": "校园卡测试"})
    assert listing.json()["data"]["total"] == 0


def test_photo_endpoint_hides_no_photo_moderated_and_deleted_items(lost_found_client):
    for item_id in [201, 204, 205]:
        assert lost_found_client.get(f"{LIST_PATH}/{item_id}/image").status_code == 404


def test_concurrent_resolve_updates_the_record_once(lost_found_client):
    ready = Barrier(2, timeout=5)
    url = f"{LIST_PATH}/201/resolve"

    def resolve():
        ready.wait()
        return lost_found_client.patch(url, headers=OWNER)

    with ThreadPoolExecutor(max_workers=2) as executor:
        first, second = executor.submit(resolve), executor.submit(resolve)
        results = sorted(
            (first.result(timeout=10), second.result(timeout=10)), key=lambda r: r.status_code
        )

    assert [response.status_code for response in results] == [200, 409]
    assert results[1].json()["code"] == "INVALID_STATE_TRANSITION"
    detail = lost_found_client.get(f"{LIST_PATH}/201").json()["data"]
    assert detail["status"] == "resolved"
    assert detail["resolved_at"] == results[0].json()["data"]["resolved_at"]
