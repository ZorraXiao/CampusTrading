from dataclasses import dataclass
from typing import Any

from sqlalchemy import (
    BigInteger,
    Boolean,
    DateTime,
    String,
    Text,
    column,
    func,
    or_,
    select,
    table,
    update,
)
from sqlalchemy.orm import Session
from sqlalchemy.sql.elements import ColumnElement
from sqlalchemy.sql.selectable import TableClause

from app.modules.admin.model import AdminAuditLog
from app.modules.admin.schema import AdminErrandData, AdminLostFoundData, AdminProductData
from app.modules.auth.model import User

# Only fixed schema identifiers from db/init/01_schema.sql. Never take a table or
# column name from HTTP input. Core projections avoid duplicate business ORM models.
USERS = User.__table__
USER_FIELDS = tuple(
    USERS.c[name]
    for name in (
        "id",
        "username",
        "nickname",
        "phone",
        "role",
        "is_active",
        "banned_at",
        "banned_reason",
        "created_at",
        "updated_at",
    )
)


def content_table(name: str, owner: str, *extra) -> TableClause:
    return table(
        name,
        column("id", BigInteger),
        column(owner, BigInteger),
        column("status", String),
        column("moderation_status", String),
        column("taken_down_reason", String),
        column("taken_down_at", DateTime),
        column("is_deleted", Boolean),
        column("deleted_at", DateTime),
        column("deleted_by", BigInteger),
        column("created_at", DateTime),
        column("updated_at", DateTime),
        *extra,
    )


@dataclass(frozen=True)
class Resource:
    target_type: str
    table: TableClause
    owner_field: str
    keyword_fields: tuple[str, ...]
    dto: type[AdminProductData] | type[AdminLostFoundData] | type[AdminErrandData]

    @property
    def fields(self):
        t = self.table
        name = "seller_name" if self.target_type == "product" else "publisher_nickname"
        return (
            *t.c,
            t.c[self.owner_field].label("owner_id"),
            USERS.c.nickname.label("owner_nickname"),
            USERS.c.nickname.label(name),
        )


PRODUCT = Resource(
    "product",
    content_table(
        "products",
        "seller_id",
        column("title", String),
        column("price_cents", BigInteger),
        column("category_id", BigInteger),
        column("description", Text),
    ),
    "seller_id",
    ("title",),
    AdminProductData,
)
LOST_FOUND = Resource(
    "lost_found",
    content_table(
        "lost_found_items",
        "publisher_id",
        column("item_type", String),
        column("item_name", String),
        column("location", String),
        column("description", Text),
    ),
    "publisher_id",
    ("item_name", "location"),
    AdminLostFoundData,
)
ERRAND = Resource(
    "errand",
    content_table(
        "errands",
        "publisher_id",
        column("accepter_id", BigInteger),
        column("start_location", String),
        column("end_location", String),
        column("fee_cents", BigInteger),
        column("item_desc", Text),
    ),
    "publisher_id",
    ("start_location", "end_location", "item_desc"),
    AdminErrandData,
)


class AdminRepository:
    def __init__(self, db: Session):
        self.db = db

    def list_users(
        self,
        *,
        page: int,
        page_size: int,
        keyword: str | None,
        role: str | None,
        is_active: bool | None,
    ):
        filters: list[ColumnElement[bool]] = []
        if keyword:
            filters.append(
                or_(
                    *(
                        USERS.c[key].contains(keyword, autoescape=True)
                        for key in ("username", "nickname", "phone")
                    )
                )
            )
        if role is not None:
            filters.append(USERS.c.role == role)
        if is_active is not None:
            filters.append(USERS.c.is_active == is_active)
        total = self.db.scalar(select(func.count()).select_from(USERS).where(*filters)) or 0
        rows = (
            self.db.execute(
                select(*USER_FIELDS)
                .where(*filters)
                .order_by(USERS.c.created_at.desc(), USERS.c.id.desc())
                .offset((page - 1) * page_size)
                .limit(page_size)
            )
            .mappings()
            .all()
        )
        return total, rows

    def get_user(self, user_id: int, *, lock: bool = False):
        stmt = select(*USER_FIELDS).where(USERS.c.id == user_id)
        if lock:
            stmt = stmt.with_for_update()
        return self.db.execute(stmt).mappings().one_or_none()

    def change_user(self, user_id: int, values: dict[str, Any]):
        self.db.execute(update(USERS).where(USERS.c.id == user_id).values(**values))

    def list_content(
        self,
        resource: Resource,
        *,
        page: int,
        page_size: int,
        keyword: str | None,
        moderation_status: str | None,
        include_deleted: bool,
    ):
        t = resource.table
        joined = t.join(USERS, t.c[resource.owner_field] == USERS.c.id)
        filters: list[ColumnElement[bool]] = []
        if not include_deleted:
            filters.append(t.c.is_deleted.is_(False))
        if moderation_status is not None:
            filters.append(t.c.moderation_status == moderation_status)
        if keyword:
            filters.append(
                or_(
                    *(
                        t.c[key].contains(keyword, autoescape=True)
                        for key in resource.keyword_fields
                    ),
                    USERS.c.nickname.contains(keyword, autoescape=True),
                )
            )
        total = self.db.scalar(select(func.count()).select_from(joined).where(*filters)) or 0
        rows = (
            self.db.execute(
                select(*resource.fields)
                .select_from(joined)
                .where(*filters)
                .order_by(t.c.created_at.desc(), t.c.id.desc())
                .offset((page - 1) * page_size)
                .limit(page_size)
            )
            .mappings()
            .all()
        )
        return total, rows

    def get_content(self, resource: Resource, item_id: int, *, lock: bool = False):
        t = resource.table
        stmt = (
            select(*resource.fields)
            .select_from(t.join(USERS, t.c[resource.owner_field] == USERS.c.id))
            .where(t.c.id == item_id)
        )
        if lock:
            # A locking read sees the latest committed state under MySQL REPEATABLE READ.
            stmt = stmt.with_for_update()
        return self.db.execute(stmt).mappings().one_or_none()

    def change_content(self, resource: Resource, item_id: int, values: dict[str, Any]):
        t = resource.table
        self.db.execute(update(t).where(t.c.id == item_id).values(**values))

    def add_audit(self, **values):
        self.db.add(AdminAuditLog(**values))
        self.db.flush()
