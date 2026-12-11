from datetime import UTC, datetime
from typing import Literal

from pydantic import BaseModel, Field

ProductStatus = Literal["on_sale", "off_shelf"]


def format_utc_iso(value: datetime | str | None) -> str | None:
    if value is None:
        return None
    if isinstance(value, str):
        text_val = value.strip()
        if not text_val:
            return None
        if text_val.endswith("Z") or "+" in text_val[10:]:
            return text_val
        return text_val.replace(" ", "T") + "Z"
    dt = value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)
    return dt.strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"


class ProductItem(BaseModel):
    id: int
    seller_id: str | None = None
    title: str
    price: str
    price_cents: int
    category_id: int
    category_name: str
    seller_name: str
    cover_image_url: str | None = None
    status: str
    moderation_status: str = "normal"
    created_at: str | None = None


class ProductListData(BaseModel):
    page: int
    page_size: int
    total: int
    items: list[ProductItem]


class ProductDetailData(BaseModel):
    id: int
    seller_id: str
    title: str
    price: str
    price_cents: int
    category_id: int
    category_name: str
    seller_name: str
    description: str
    contact_info: str | None = None
    status: str
    moderation_status: str = "normal"
    off_shelf_at: str | None = None
    created_at: str | None = None
    updated_at: str | None = None
    images: list[str] = Field(default_factory=list)


class ProductOffShelfData(BaseModel):
    id: int
    status: str


class ProductUpdate(BaseModel):
    title: str | None = None
    price: str | None = None
    price_cents: int | None = None
    description: str | None = None
    category_id: int | None = None
    contact_info: str | None = None


class ProductCreate(BaseModel):
    title: str
    price: str | None = None
    price_cents: int | None = None
    description: str
    category_id: int
    contact_info: str
    images: list[str] = Field(default_factory=list)


class PersonalProductItem(BaseModel):
    id: str
    seller_id: str
    publisher_nickname: str
    title: str
    price_cents: int
    description: str
    category_id: int
    category_name: str
    cover_url: str | None = None
    contact_info: str | None = None
    status: str
    moderation_status: str
    taken_down_reason: str | None = None
    off_shelf_at: str | None = None
    created_at: str | None = None
    updated_at: str | None = None


class PersonalProductPage(BaseModel):
    page: int
    page_size: int
    total: int
    items: list[PersonalProductItem]
