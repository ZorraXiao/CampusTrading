from datetime import datetime

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.exceptions import register_exception_handlers
from app.modules.errand.database import get_db
from app.modules.errand.models import Base, Errand, User
from app.modules.errand.router import router as errand_router

API = "/api/v1/errands"


def _headers(user_id: int) -> dict[str, str]:
    return {"X-User-Id": str(user_id)}


@pytest.fixture()
def client():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    testing_session = sessionmaker(bind=engine, autoflush=False, expire_on_commit=True)

    with testing_session() as db:
        db.add_all(
            [
                User(id=1, nickname="平台管理员", phone="13800000001", role="admin"),
                User(id=2, nickname="林同学", phone="13800000002"),
                User(id=3, nickname="周同学", phone="13800000003"),
                User(id=4, nickname="陈同学", phone="13800000004"),
                User(
                    id=5,
                    nickname="测试封禁号",
                    phone="13800000005",
                    is_active=False,
                ),
            ]
        )
        db.add_all(
            [
                Errand(
                    id=301,
                    publisher_id=3,
                    accepter_id=None,
                    start_location="北门菜鸟驿站",
                    end_location="梅园 5 栋楼下",
                    fee_cents=500,
                    item_desc="代取中号快递一个，18点前送达即可。",
                    contact_info="13800000003",
                    status="pending",
                    created_at=datetime(2026, 11, 22, 9, 0, 0),
                ),
                Errand(
                    id=302,
                    publisher_id=3,
                    accepter_id=2,
                    start_location="西区打印店",
                    end_location="一教 105 教室",
                    fee_cents=300,
                    item_desc="帮忙取已打印好的实验报告两份。",
                    contact_info="13800000003",
                    status="in_progress",
                    accepted_at=datetime(2026, 11, 22, 9, 20, 0),
                    created_at=datetime(2026, 11, 22, 9, 5, 0),
                ),
                Errand(
                    id=303,
                    publisher_id=4,
                    accepter_id=2,
                    start_location="二食堂一楼窗口",
                    end_location="竹园 2 栋宿管处",
                    fee_cents=400,
                    item_desc="代买一份打包米饭，已送到宿管处待确认。",
                    contact_info="13800000004",
                    status="pending_confirm",
                    accepted_at=datetime(2026, 11, 22, 4, 10, 0),
                    delivered_at=datetime(2026, 11, 22, 4, 35, 0),
                    created_at=datetime(2026, 11, 22, 4, 0, 0),
                ),
                Errand(
                    id=304,
                    publisher_id=2,
                    accepter_id=4,
                    start_location="南门丰巢快递柜",
                    end_location="兰园 3 栋楼下",
                    fee_cents=600,
                    item_desc="代取书籍包裹一件，已完成交付。",
                    contact_info="13800000002",
                    status="completed",
                    accepted_at=datetime(2026, 11, 21, 3, 10, 0),
                    delivered_at=datetime(2026, 11, 21, 3, 30, 0),
                    completed_at=datetime(2026, 11, 21, 3, 45, 0),
                    created_at=datetime(2026, 11, 21, 3, 0, 0),
                ),
            ]
        )
        db.commit()

    def override_get_db():
        db = testing_session()
        try:
            yield db
        finally:
            db.close()

    api_app = FastAPI()
    register_exception_handlers(api_app)
    api_app.include_router(errand_router, prefix="/api/v1/errands")

    api_app.dependency_overrides[get_db] = override_get_db
    with TestClient(api_app, raise_server_exceptions=False) as test_client:
        yield test_client
    api_app.dependency_overrides.clear()
    engine.dispose()


def test_hall_only_shows_pending_and_in_progress(client):
    response = client.get(API)

    assert response.status_code == 200
    body = response.json()
    assert body["code"] == "SUCCESS"
    assert body["data"]["total"] == 2
    assert [item["id"] for item in body["data"]["items"]] == ["302", "301"]
    assert all("contact_info" not in item for item in body["data"]["items"])


def test_hall_filters_and_validation(client):
    assert client.get(API, params={"status": "in_progress"}).json()["data"]["total"] == 1
    assert client.get(API, params={"keyword": "打印"}).json()["data"]["items"][0]["id"] == "302"
    assert client.get(API, params={"status": "completed"}).status_code == 422
    assert client.get(API, params={"page_size": 101}).status_code == 422


def test_detail_contact_visibility(client):
    visitor = client.get(f"{API}/301").json()["data"]
    assert visitor["contact_info"] is None

    other_user = client.get(f"{API}/301", headers=_headers(2)).json()["data"]
    assert other_user["contact_info"] is None

    publisher = client.get(f"{API}/301", headers=_headers(3)).json()["data"]
    assert publisher["contact_info"] == "13800000003"

    accepter = client.get(f"{API}/302", headers=_headers(2)).json()["data"]
    assert accepter["contact_info"] == "13800000003"

    completed = client.get(f"{API}/304", headers=_headers(2)).json()["data"]
    assert completed["contact_info"] is None

    missing = client.get(f"{API}/999")
    assert missing.status_code == 404
    assert missing.json()["code"] == "ERRAND_NOT_FOUND"


def test_create_errand_defaults_contact_to_user_phone(client):
    payload = {
        "start_location": "北门快递点",
        "end_location": "竹园 1 栋",
        "fee_cents": 450,
        "item_desc": "代取一个小包裹，下午五点前送达。",
    }
    response = client.post(API, json=payload, headers=_headers(2))

    assert response.status_code == 201
    body = response.json()
    assert body["code"] == "SUCCESS"
    assert body["data"]["status"] == "pending"
    assert body["data"]["publisher"]["id"] == "2"
    assert body["data"]["contact_info"] == "13800000002"
    assert body["data"]["fee_cents"] == 450


def test_create_errand_validation(client):
    base = {
        "start_location": "北门",
        "end_location": "宿舍",
        "fee_cents": 500,
        "item_desc": "代取快递一件。",
    }
    assert client.post(API, json={**base, "fee_cents": 0}, headers=_headers(2)).status_code == 422
    assert (
        client.post(API, json={**base, "item_desc": "   "}, headers=_headers(2)).status_code == 422
    )
    short_desc = client.post(API, json={**base, "item_desc": "取件"}, headers=_headers(2))
    assert short_desc.status_code == 201
    assert client.post(API, json={**base, "unknown": "x"}, headers=_headers(2)).status_code == 422


def test_create_requires_active_user(client):
    payload = {
        "start_location": "北门",
        "end_location": "宿舍",
        "fee_cents": 500,
        "item_desc": "代取快递一件。",
    }
    no_auth = client.post(API, json=payload)
    assert no_auth.status_code == 401
    assert no_auth.json()["code"] == "UNAUTHENTICATED"

    banned = client.post(API, json=payload, headers=_headers(5))
    assert banned.status_code == 403
    assert banned.json()["code"] == "FORBIDDEN"


def test_accept_flow_duplicate_and_self_accept(client):
    first = client.post(f"{API}/301/accept", headers=_headers(4))
    assert first.status_code == 200
    assert first.json()["data"]["status"] == "in_progress"
    assert first.json()["data"]["accepter"]["id"] == "4"
    assert first.json()["data"]["accepted_at"].endswith("Z")

    duplicate = client.post(f"{API}/301/accept", headers=_headers(2))
    assert duplicate.status_code == 409
    assert duplicate.json()["code"] == "ERRAND_ALREADY_ACCEPTED"

    self_accept = client.post(f"{API}/301/accept", headers=_headers(3))
    assert self_accept.status_code == 403
    assert self_accept.json()["code"] == "FORBIDDEN"

    created = client.post(
        API,
        json={
            "start_location": "北门",
            "end_location": "宿舍",
            "fee_cents": 500,
            "item_desc": "自己发布的任务不能自己接。",
        },
        headers=_headers(4),
    ).json()["data"]
    own_task = client.post(f"{API}/{created['id']}/accept", headers=_headers(4))
    assert own_task.status_code == 403


def test_deliver_and_complete_flow(client):
    delivered = client.post(f"{API}/302/deliver", headers=_headers(2))
    assert delivered.status_code == 200
    assert delivered.json()["data"]["status"] == "pending_confirm"
    assert delivered.json()["data"]["delivered_at"] is not None

    not_accepter = client.post(f"{API}/302/deliver", headers=_headers(3))
    assert not_accepter.status_code == 403

    accepter_complete = client.post(f"{API}/302/complete", headers=_headers(2))
    assert accepter_complete.status_code == 403

    completed = client.post(f"{API}/302/complete", headers=_headers(3))
    assert completed.status_code == 200
    assert completed.json()["data"]["status"] == "completed"
    assert completed.json()["data"]["contact_info"] is None

    repeat = client.post(f"{API}/302/complete", headers=_headers(3))
    assert repeat.status_code == 409
    assert repeat.json()["code"] == "INVALID_STATE_TRANSITION"


def test_state_conflicts(client):
    accept_in_progress = client.post(f"{API}/302/accept", headers=_headers(4))
    assert accept_in_progress.status_code == 409
    assert accept_in_progress.json()["code"] == "ERRAND_ALREADY_ACCEPTED"

    deliver_pending = client.post(f"{API}/301/deliver", headers=_headers(2))
    assert deliver_pending.status_code == 403

    complete_in_progress = client.post(f"{API}/302/complete", headers=_headers(3))
    assert complete_in_progress.status_code == 409
    assert complete_in_progress.json()["code"] == "INVALID_STATE_TRANSITION"


def test_my_published_and_accepted_lists(client):
    mine = client.get(f"{API}/mine", headers=_headers(3))
    assert mine.status_code == 200
    assert [item["id"] for item in mine.json()["data"]["items"]] == ["302", "301"]

    accepted = client.get(f"{API}/accepted", headers=_headers(2))
    assert accepted.status_code == 200
    assert [item["id"] for item in accepted.json()["data"]["items"]] == ["302", "303"]

    completed_only = client.get(
        f"{API}/accepted", params={"status": "completed"}, headers=_headers(4)
    )
    assert [item["id"] for item in completed_only.json()["data"]["items"]] == ["304"]

    assert client.get(f"{API}/mine").status_code == 401


def test_pagination_meta(client):
    response = client.get(API, params={"page": 1, "page_size": 1})

    data = response.json()["data"]
    assert data["page"] == 1
    assert data["page_size"] == 1
    assert data["total"] == 2
    assert len(data["items"]) == 1
