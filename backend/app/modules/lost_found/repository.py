from datetime import datetime

from sqlalchemy import RowMapping, case, func, insert, or_, select, update
from sqlalchemy.orm import Session

from app.modules.auth.model import User
from app.modules.lost_found.model import lost_found_items
from app.modules.lost_found.schema import LostFoundFilters

items = lost_found_items.c
users = User.__table__
_not_deleted = items.is_deleted.is_(False)
_normal = items.moderation_status == "normal"
_contact_when_active = case((_normal & (items.status != "resolved"), items.contact_info)).label(
    "contact_info"
)
_visible_to_owner = (
    select(
        items.id,
        items.publisher_id,
        users.c.nickname.label("publisher_nickname"),
        items.item_type,
        items.item_name,
        items.location,
        items.description,
        (_normal & items.image_content_type.is_not(None)).label("has_image"),
        items.status,
        items.resolved_at,
        items.created_at,
        items.updated_at,
    )
    .join(users, users.c.id == items.publisher_id)
    .where(_not_deleted)
)
_public_items = _visible_to_owner.where(_normal)
_personal_items = _visible_to_owner.add_columns(
    items.moderation_status, items.taken_down_reason, _contact_when_active
)


def list_items(
    session: Session,
    filters: LostFoundFilters,
    *,
    publisher_id: int | None = None,
) -> tuple[list[RowMapping], int]:
    query = _public_items
    if publisher_id is not None:
        query = _personal_items.where(items.publisher_id == publisher_id)
    keyword = filters.keyword.strip()
    if keyword:
        query = query.where(
            or_(
                items.item_name.contains(keyword, autoescape=True),
                items.location.contains(keyword, autoescape=True),
                items.description.contains(keyword, autoescape=True),
            )
        )
    if filters.item_type is not None:
        query = query.where(items.item_type == filters.item_type)
    if filters.status is not None:
        query = query.where(items.status == filters.status)

    total = session.scalar(select(func.count()).select_from(query.subquery())) or 0
    offset = (filters.page - 1) * filters.page_size
    if offset >= total:
        return [], total

    columns = (items.created_at, items.id) if filters.sort == "created_at" else (items.id,)
    ordering = [column.desc() if filters.order == "desc" else column.asc() for column in columns]
    page = query.order_by(*ordering).limit(filters.page_size).offset(offset)
    return list(session.execute(page).mappings()), total


def get_item(session: Session, item_id: int, *, show_contact: bool = False) -> RowMapping | None:
    query = _public_items.where(items.id == item_id)
    if show_contact:
        query = query.add_columns(_contact_when_active)
    return session.execute(query).mappings().one_or_none()


def get_personal_item(session: Session, item_id: int) -> RowMapping | None:
    query = _personal_items.where(items.id == item_id)
    return session.execute(query).mappings().one_or_none()


def get_item_image(session: Session, item_id: int) -> RowMapping | None:
    query = select(items.image_data, items.image_content_type).where(
        items.id == item_id, _not_deleted, _normal, items.image_content_type.is_not(None)
    )
    return session.execute(query).mappings().one_or_none()


def get_item_for_update(session: Session, item_id: int) -> RowMapping | None:
    query = (
        select(items.publisher_id, items.status, items.moderation_status)
        .where(items.id == item_id, _not_deleted)
        .with_for_update()
    )
    return session.execute(query).mappings().one_or_none()


def insert_item(session: Session, values: dict[str, object]) -> int:
    result = session.execute(insert(lost_found_items).values(values))
    return result.inserted_primary_key[0]


def update_item(session: Session, item_id: int, values: dict[str, object]) -> None:
    session.execute(update(lost_found_items).where(items.id == item_id).values(values))


def resolve_item_if_open(session: Session, item_id: int, user_id: int, now: datetime) -> bool:
    stmt = (
        update(lost_found_items)
        .where(
            items.id == item_id,
            items.publisher_id == user_id,
            _not_deleted,
            _normal,
            items.status.in_(("searching", "unclaimed")),
        )
        .values(status="resolved", resolved_at=now, updated_at=now)
    )
    return session.execute(stmt).rowcount == 1
