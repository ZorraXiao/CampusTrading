from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime

from sqlalchemy.orm import Session

from app.core.exceptions import AppError
from app.modules.lost_found import repository
from app.modules.lost_found.schema import (
    LostFoundCreate,
    LostFoundFilters,
    LostFoundItem,
    LostFoundPage,
    LostFoundUpdate,
    PersonalLostFoundItem,
    PersonalLostFoundPage,
)


def _page_data(
    session: Session,
    filters: LostFoundFilters,
    *,
    publisher_id: int | None = None,
) -> dict[str, object]:
    rows, total = repository.list_items(session, filters, publisher_id=publisher_id)
    return {"items": rows, "total": total, "page": filters.page, "page_size": filters.page_size}


def list_items(session: Session, filters: LostFoundFilters) -> LostFoundPage:
    return LostFoundPage.model_validate(_page_data(session, filters))


def list_personal_items(
    session: Session, filters: LostFoundFilters, user_id: int
) -> PersonalLostFoundPage:
    return PersonalLostFoundPage.model_validate(_page_data(session, filters, publisher_id=user_id))


def get_item(session: Session, item_id: int, *, show_contact: bool = False) -> LostFoundItem:
    row = repository.get_item(session, item_id, show_contact=show_contact)
    if row is None:
        raise AppError("LOST_FOUND_NOT_FOUND", 404, "失物信息不存在或不可见")
    return LostFoundItem.model_validate(row)


def get_personal_item(session: Session, item_id: int, user_id: int) -> PersonalLostFoundItem:
    row = repository.get_personal_item(session, item_id)
    if row is None:
        raise AppError("LOST_FOUND_NOT_FOUND", 404, "失物信息不存在或不可见")
    if row["publisher_id"] != user_id:
        raise AppError("FORBIDDEN", 403, "仅发布者可以查看此记录")
    return PersonalLostFoundItem.model_validate(row)


def _require_editable_item(session: Session, item_id: int, user_id: int) -> None:
    # Hold the item row lock until the update commits, including when another request resolves it.
    row = repository.get_item_for_update(session, item_id)
    if row is None:
        raise AppError("LOST_FOUND_NOT_FOUND", 404, "失物信息不存在或不可见")
    if row["publisher_id"] != user_id:
        raise AppError("FORBIDDEN", 403, "仅发布者可以操作此信息")
    if row["moderation_status"] == "taken_down":
        raise AppError("INVALID_STATE_TRANSITION", 409, "该信息已违规下架，无法修改或完结")
    if row["status"] == "resolved":
        raise AppError("INVALID_STATE_TRANSITION", 409, "该信息已完结")


@contextmanager
def _write_transaction(session: Session) -> Iterator[None]:
    try:
        yield
        session.commit()
    except Exception:
        session.rollback()
        raise


def _utc_now_for_mysql() -> datetime:
    # MySQL DATETIME(3) stores a timezone-free UTC value with millisecond precision.
    now = datetime.now(UTC)
    return now.replace(tzinfo=None, microsecond=now.microsecond // 1_000 * 1_000)


def get_item_image(session: Session, item_id: int) -> tuple[bytes, str]:
    row = repository.get_item_image(session, item_id)
    if row is None:
        raise AppError("LOST_FOUND_NOT_FOUND", 404, "图片不存在或不可见")
    return row["image_data"], row["image_content_type"]


def create_item(
    session: Session,
    user_id: int,
    payload: LostFoundCreate,
    *,
    image: tuple[bytes, str] | None = None,
) -> LostFoundItem:
    if payload.image_url is not None:
        raise AppError("VALIDATION_ERROR", 422, "请通过带图发布接口上传图片文件")

    now = _utc_now_for_mysql()
    values = payload.model_dump(exclude={"image_url"})
    values.update(
        publisher_id=user_id,
        status="searching" if payload.item_type == "lost" else "unclaimed",
        created_at=now,
        updated_at=now,
        moderation_status="normal",
        is_deleted=False,
    )
    if image is not None:
        values.update(image_data=image[0], image_content_type=image[1])
    with _write_transaction(session):
        item_id = repository.insert_item(session, values)
        return get_item(session, item_id, show_contact=True)


def edit_item(
    session: Session, item_id: int, user_id: int, payload: LostFoundUpdate
) -> LostFoundItem:
    if not payload:
        raise AppError("BAD_REQUEST", 400, "请至少提供一个要修改的字段")

    with _write_transaction(session):
        _require_editable_item(session, item_id, user_id)
        repository.update_item(session, item_id, {**payload, "updated_at": _utc_now_for_mysql()})
        return get_item(session, item_id, show_contact=True)


def resolve_item(session: Session, item_id: int, user_id: int) -> LostFoundItem:
    with _write_transaction(session):
        if not repository.resolve_item_if_open(session, item_id, user_id, _utc_now_for_mysql()):
            _require_editable_item(session, item_id, user_id)
            raise AppError("INVALID_STATE_TRANSITION", 409, "该信息的状态已变化，请刷新后重试")
        return get_item(session, item_id)
