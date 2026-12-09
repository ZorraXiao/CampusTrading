from datetime import datetime, timezone
from typing import Annotated, Generic, Literal, TypeVar

from pydantic import (
    BaseModel,
    BeforeValidator,
    ConfigDict,
    StrictBool,
    StringConstraints,
    field_validator,
)

ID = Annotated[str, BeforeValidator(str)]
Reason = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=255)]
ModerationStatus = Literal["normal", "taken_down"]
ModerationAction = Literal["take_down", "restore", "soft_delete"]


class UserStatusRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    is_active: StrictBool
    reason: Reason


class ModerationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    action: ModerationAction
    reason: Reason


class Timestamped(BaseModel):
    created_at: datetime
    updated_at: datetime

    @field_validator("*", mode="after")
    @classmethod
    def normalize_datetime(cls, value):
        if isinstance(value, datetime):
            return (
                value.replace(tzinfo=timezone.utc)
                if value.tzinfo is None
                else value.astimezone(timezone.utc)
            )
        return value


class AdminUserData(Timestamped):
    id: ID
    username: str
    nickname: str
    phone: str
    role: Literal["user", "admin"]
    is_active: bool
    banned_at: datetime | None
    banned_reason: str | None


class ContentData(Timestamped):
    id: ID
    owner_id: ID
    owner_nickname: str
    status: str
    moderation_status: ModerationStatus
    taken_down_reason: str | None
    taken_down_at: datetime | None
    is_deleted: bool
    deleted_at: datetime | None
    deleted_by: ID | None


class AdminProductData(ContentData):
    seller_id: ID
    seller_name: str
    title: str
    description: str
    price_cents: int
    category_id: ID


class AdminLostFoundData(ContentData):
    publisher_id: ID
    publisher_nickname: str
    item_type: Literal["lost", "found"]
    item_name: str
    location: str
    description: str


class AdminErrandData(ContentData):
    publisher_id: ID
    publisher_nickname: str
    accepter_id: ID | None
    start_location: str
    end_location: str
    fee_cents: int
    item_desc: str


T = TypeVar("T")


class AdminPage(BaseModel, Generic[T]):
    page: int
    page_size: int
    total: int
    items: list[T]
