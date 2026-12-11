"""Prepare repeatable lost-and-found test records through the local API."""

import argparse
from getpass import getpass
from io import BytesIO

import httpx
from PIL import Image, ImageDraw

LOST_FOUND = "/lost-found"
PERSONAL = "/users/me/lost-found"


def make_test_photo() -> bytes:
    image = Image.new("RGB", (480, 300), "#e8eff5")
    drawing = ImageDraw.Draw(image)
    drawing.rounded_rectangle((60, 45, 420, 255), radius=18, fill="#285b8c")
    drawing.rounded_rectangle((90, 95, 155, 195), radius=6, fill="#b9d9f2")
    drawing.text((180, 118), "CAMPUS CARD", fill="white")
    drawing.text((180, 150), "TEST PHOTO", fill="white")
    with BytesIO() as output:
        image.save(output, format="PNG")
        return output.getvalue()


def response_data(response: httpx.Response, expected: int) -> dict:
    if response.status_code != expected:
        raise RuntimeError(
            f"{response.request.method} {response.request.url.path} "
            f"应返回 {expected}，实际为 {response.status_code}"
        )
    return response.json()["data"]


def sign_in(client: httpx.Client, username: str, password: str) -> dict[str, str]:
    response = client.post("/auth/login", json={"username": username, "password": password})
    token = response_data(response, 200)["access_token"]
    return {"Authorization": f"Bearer {token}"}


def find_demo(client: httpx.Client, headers: dict[str, str], name: str) -> dict | None:
    response = client.get(PERSONAL, headers=headers, params={"keyword": name})
    items = response_data(response, 200)["items"]
    return next((item for item in items if item["item_name"] == name), None)


def seed_demo(client: httpx.Client, password: str, batch: int) -> None:
    lin = sign_in(client, "lin_stu", password)
    zhou = sign_in(client, "zhou_stu", password)
    prefix = f"【成员9联调#{batch}】"
    cases = (
        (lin, f"{prefix}蓝色校园卡", "found", "图书馆一楼", True, False),
        (zhou, f"{prefix}黑色折叠伞", "lost", "二教门口", False, False),
        (lin, f"{prefix}已找回的钥匙", "lost", "南区食堂", False, True),
    )
    photo = make_test_photo()
    for headers, name, kind, location, with_photo, resolved in cases:
        item = find_demo(client, headers, name)
        if item is None:
            payload = {
                "item_type": kind,
                "item_name": name,
                "location": location,
                "contact_info": "member9-demo@example.test",
                "description": "仅供本地系统测试使用。",
            }
            if with_photo:
                response = client.post(
                    f"{LOST_FOUND}/with-image",
                    headers=headers,
                    data=payload,
                    files={"image": ("campus-card.png", photo, "image/png")},
                )
            else:
                response = client.post(LOST_FOUND, headers=headers, json=payload)
            item = response_data(response, 201)

        if resolved and item["status"] != "resolved":
            response = client.patch(f"{LOST_FOUND}/{item['id']}/resolve", headers=headers)
            item = response_data(response, 200)
        print(f"{item['id']}  {item['status']}  {name}")


def main() -> None:
    parser = argparse.ArgumentParser(description="准备本地失物招领联调记录")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--batch", type=int, default=1, help="换一个批次可生成新的测试记录")
    args = parser.parse_args()
    password = getpass("请输入团队测试账号密码: ")
    with httpx.Client(
        base_url=f"http://127.0.0.1:{args.port}/api/v1", timeout=10, trust_env=False
    ) as client:
        seed_demo(client, password, args.batch)


if __name__ == "__main__":
    main()
