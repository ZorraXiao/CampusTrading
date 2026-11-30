from collections.abc import Mapping
from datetime import UTC, datetime
from typing import Annotated, Literal

from pydantic import (
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    field_validator,
    model_validator,
    with_config,
)
from typing_extensions import TypedDict

ItemType = Literal["lost", "found"]
ItemStatus = Literal["searching", "unclaimed", "resolved"]
ItemName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=64)]
Location = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
Contact = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
Description = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]


class LostFoundFilters(BaseModel):
    model_config = ConfigDict(extra="forbid")

    keyword: Annotated[str, Field(max_length=100)] = ""
    item_type: ItemType | None = None
    status: ItemStatus | None = None
    page: Annotated[int, Field(ge=1)] = 1
    page_size: Annotated[int, Field(ge=1, le=100)] = 20
    sort: Literal["created_at", "id"] = "created_at"
    order: Literal["asc", "desc"] = "desc"

    @field_validator("item_type", mode="before")
    @classmethod
    def empty_type_means_all(cls, value: object) -> object:
        # The frontend sends an empty value when the user selects all types.
        return None if value == "" else value


class LostFoundCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    item_type: ItemType
    item_name: ItemName
    location: Location
    contact_info: Contact
    description: Description
    image_url: str | None = Field(
        default=None, description="无图发布可省略或传 null。带图请使用 /with-image 上传文件。"
    )


@with_config(ConfigDict(extra="forbid"))
class LostFoundUpdate(TypedDict, total=False):
    item_name: ItemName
    location: Location
    contact_info: Contact
    description: Description


class LostFoundItem(BaseModel):
    id: str
    publisher_id: str
    publisher_nickname: str
    item_type: ItemType
    item_name: str
    location: str
    contact_info: str | None = None
    description: str
    image_url: str | None = None
    status: ItemStatus
    resolved_at: AwareDatetime | None
    created_at: AwareDatetime
    updated_at: AwareDatetime

    @model_validator(mode="before")
    @classmethod
    def set_image_url(cls, value: object) -> object:
        if isinstance(value, Mapping) and value.get("has_image"):
            return {**value, "image_url": f"/api/v1/lost-found/{value['id']}/image"}
        return value

    @field_validator("id", "publisher_id", mode="before")
    @classmethod
    def stringify_id(cls, value: int) -> str:
        return str(value)

    @field_validator("resolved_at", "created_at", "updated_at", mode="before")
    @classmethod
    def attach_utc_timezone(cls, value: datetime | None) -> datetime | None:
        if value is None:
            return None
        if value.tzinfo is None:
            return value.replace(tzinfo=UTC)
        return value.astimezone(UTC)


class LostFoundPage(BaseModel):
    items: list[LostFoundItem]
    total: int
    page: int
    page_size: int


class PersonalLostFoundItem(LostFoundItem):
    moderation_status: Literal["normal", "taken_down"]
    taken_down_reason: str | None


class PersonalLostFoundPage(LostFoundPage):
    items: list[PersonalLostFoundItem]
