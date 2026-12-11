from datetime import UTC, datetime
from decimal import Decimal, InvalidOperation

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.exceptions import AppError

from .schema import (
    PersonalProductItem,
    PersonalProductPage,
    ProductCreate,
    ProductDetailData,
    ProductItem,
    ProductListData,
    format_utc_iso,
)

ALLOWED_UPDATE_FIELDS = frozenset(
    {"title", "price_cents", "description", "category_id", "contact_info"}
)


def _utc_now() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None)


def _escape_like(keyword: str) -> str:
    return keyword.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _parse_price_cents(price_cents: int | None, price_str: str | None) -> int:
    if price_cents is not None:
        if price_cents <= 0:
            raise AppError(code="BAD_REQUEST", status_code=400, message="商品价格必须大于 0")
        return price_cents
    if price_str is not None and price_str.strip():
        try:
            cents = int((Decimal(price_str.strip()) * 100).quantize(Decimal("1")))
        except (InvalidOperation, ValueError) as exc:
            raise AppError(
                code="BAD_REQUEST", status_code=400, message="商品价格格式不正确"
            ) from exc
        if cents <= 0:
            raise AppError(code="BAD_REQUEST", status_code=400, message="商品价格必须大于 0")
        return cents
    raise AppError(code="BAD_REQUEST", status_code=400, message="商品价格不能为空")


def _visible_contact(row) -> str | None:
    if row["status"] == "off_shelf" or row["moderation_status"] == "taken_down":
        return None
    return row["contact_info"]


def _to_personal_item(row) -> PersonalProductItem:
    return PersonalProductItem(
        id=str(row["id"]),
        seller_id=str(row["seller_id"]),
        publisher_nickname=row["seller_name"],
        title=row["title"],
        price_cents=int(row["price_cents"]),
        description=row["description"],
        category_id=int(row["category_id"]),
        category_name=row["category_name"],
        cover_url=row["cover_url"],
        contact_info=_visible_contact(row),
        status=row["status"],
        moderation_status=row["moderation_status"],
        taken_down_reason=row["taken_down_reason"],
        off_shelf_at=format_utc_iso(row["off_shelf_at"]),
        created_at=format_utc_iso(row["created_at"]),
        updated_at=format_utc_iso(row["updated_at"]),
    )


def get_products_from_db(db: Session, page: int, page_size: int) -> ProductListData:
    count_sql = text(
        """
        SELECT COUNT(*) FROM products
        WHERE is_deleted = 0 AND moderation_status = 'normal' AND status = 'on_sale'
        """
    )
    total = db.execute(count_sql).scalar() or 0

    offset = (page - 1) * page_size
    query_sql = text(
        """
        SELECT p.id, p.seller_id, p.category_id, p.title, p.price_cents,
               p.status, p.moderation_status, p.created_at,
               u.nickname AS seller_name,
               c.name AS category_name,
               (SELECT pi.image_url FROM product_images pi
                WHERE pi.product_id = p.id
                ORDER BY pi.sort_order ASC, pi.id ASC LIMIT 1) AS cover_image_url
        FROM products p
        JOIN users u ON p.seller_id = u.id
        JOIN product_categories c ON p.category_id = c.id
        WHERE p.is_deleted = 0 AND p.moderation_status = 'normal' AND p.status = 'on_sale'
        ORDER BY p.created_at DESC, p.id DESC
        LIMIT :limit OFFSET :offset
        """
    )
    rows = db.execute(query_sql, {"limit": page_size, "offset": offset}).mappings().all()

    items = [
        ProductItem(
            id=row["id"],
            seller_id=str(row["seller_id"]),
            title=row["title"],
            price=f"{row['price_cents'] / 100:.2f}",
            price_cents=int(row["price_cents"]),
            category_id=int(row["category_id"]),
            category_name=row["category_name"],
            seller_name=row["seller_name"],
            cover_image_url=row["cover_image_url"],
            status=row["status"],
            moderation_status=row["moderation_status"],
            created_at=format_utc_iso(row["created_at"]),
        )
        for row in rows
    ]

    return ProductListData(page=page, page_size=page_size, total=total, items=items)


def get_product_detail(db: Session, product_id: int) -> ProductDetailData | None:
    sql = text(
        """
        SELECT p.*, u.nickname AS seller_name, c.name AS category_name
        FROM products p
        JOIN users u ON p.seller_id = u.id
        JOIN product_categories c ON p.category_id = c.id
        WHERE p.id = :id AND p.is_deleted = 0
        """
    )
    row = db.execute(sql, {"id": product_id}).mappings().first()
    if not row:
        return None

    img_sql = text(
        "SELECT image_url FROM product_images WHERE product_id = :id ORDER BY sort_order ASC, id ASC"
    )
    imgs = list(db.execute(img_sql, {"id": product_id}).scalars().all())

    return ProductDetailData(
        id=row["id"],
        seller_id=str(row["seller_id"]),
        title=row["title"],
        price=f"{row['price_cents'] / 100:.2f}",
        price_cents=int(row["price_cents"]),
        category_id=int(row["category_id"]),
        category_name=row["category_name"],
        seller_name=row["seller_name"],
        description=row["description"],
        contact_info=_visible_contact(row),
        status=row["status"],
        moderation_status=row["moderation_status"],
        off_shelf_at=format_utc_iso(row["off_shelf_at"]),
        created_at=format_utc_iso(row["created_at"]),
        updated_at=format_utc_iso(row["updated_at"]),
        images=imgs,
    )


def list_personal_products(
    db: Session,
    *,
    seller_id: int,
    page: int,
    page_size: int,
    keyword: str | None = None,
    status_filter: str | None = None,
) -> PersonalProductPage:
    conditions = ["p.is_deleted = 0", "p.seller_id = :seller_id"]
    params: dict = {"seller_id": seller_id}

    if status_filter:
        conditions.append("p.status = :status")
        params["status"] = status_filter
    if keyword:
        conditions.append(
            "(p.title LIKE :kw ESCAPE '\\' OR p.description LIKE :kw ESCAPE '\\')"
        )
        params["kw"] = f"%{_escape_like(keyword)}%"

    where_sql = " AND ".join(conditions)
    total = (
        db.execute(text(f"SELECT COUNT(*) FROM products p WHERE {where_sql}"), params).scalar() or 0
    )

    params["limit"] = page_size
    params["offset"] = (page - 1) * page_size
    rows = (
        db.execute(
            text(
                f"""
                SELECT p.*, u.nickname AS seller_name, c.name AS category_name,
                       (SELECT pi.image_url FROM product_images pi
                        WHERE pi.product_id = p.id
                        ORDER BY pi.sort_order ASC, pi.id ASC LIMIT 1) AS cover_url
                FROM products p
                JOIN users u ON p.seller_id = u.id
                JOIN product_categories c ON p.category_id = c.id
                WHERE {where_sql}
                ORDER BY p.created_at DESC, p.id DESC
                LIMIT :limit OFFSET :offset
                """
            ),
            params,
        )
        .mappings()
        .all()
    )

    return PersonalProductPage(
        page=page,
        page_size=page_size,
        total=total,
        items=[_to_personal_item(row) for row in rows],
    )


def get_personal_product_detail(
    db: Session, product_id: int, seller_id: int
) -> PersonalProductItem:
    sql = text(
        """
        SELECT p.*, u.nickname AS seller_name, c.name AS category_name,
               (SELECT pi.image_url FROM product_images pi
                WHERE pi.product_id = p.id
                ORDER BY pi.sort_order ASC, pi.id ASC LIMIT 1) AS cover_url
        FROM products p
        JOIN users u ON p.seller_id = u.id
        JOIN product_categories c ON p.category_id = c.id
        WHERE p.id = :id AND p.is_deleted = 0
        """
    )
    row = db.execute(sql, {"id": product_id}).mappings().first()
    if not row:
        raise AppError(code="PRODUCT_NOT_FOUND", status_code=404, message="商品不存在")
    if int(row["seller_id"]) != seller_id:
        raise AppError(code="FORBIDDEN", status_code=403, message="仅卖家本人可查看该商品记录")
    return _to_personal_item(row)


def off_shelf_product(db: Session, product_id: int, seller_id: int) -> None:
    row = (
        db.execute(
            text(
                "SELECT seller_id, status, moderation_status FROM products "
                "WHERE id = :id AND is_deleted = 0"
            ),
            {"id": product_id},
        )
        .mappings()
        .first()
    )
    if not row:
        raise AppError(code="PRODUCT_NOT_FOUND", status_code=404, message="商品不存在")
    if int(row["seller_id"]) != seller_id:
        raise AppError(code="FORBIDDEN", status_code=403, message="仅卖家本人可下架该商品")
    if row["moderation_status"] != "normal":
        raise AppError(
            code="INVALID_STATE_TRANSITION",
            status_code=409,
            message="该商品已违规下架，无法重复操作",
        )
    if row["status"] != "on_sale":
        raise AppError(
            code="INVALID_STATE_TRANSITION",
            status_code=409,
            message="商品当前不处于在售状态",
        )

    db.execute(
        text(
            "UPDATE products SET status = 'off_shelf', off_shelf_at = :now "
            "WHERE id = :id AND is_deleted = 0"
        ),
        {"id": product_id, "now": _utc_now()},
    )
    db.commit()


def update_product(db: Session, product_id: int, seller_id: int, data: dict) -> None:
    row = (
        db.execute(
            text(
                "SELECT seller_id, moderation_status FROM products WHERE id = :id AND is_deleted = 0"
            ),
            {"id": product_id},
        )
        .mappings()
        .first()
    )
    if not row:
        raise AppError(code="PRODUCT_NOT_FOUND", status_code=404, message="商品不存在")
    if int(row["seller_id"]) != seller_id:
        raise AppError(code="FORBIDDEN", status_code=403, message="仅卖家本人可编辑该商品")
    if row["moderation_status"] != "normal":
        raise AppError(
            code="INVALID_STATE_TRANSITION",
            status_code=409,
            message="违规下架商品不可编辑",
        )

    if "price" in data or "price_cents" in data:
        price_str = data.pop("price", None)
        price_cents = data.pop("price_cents", None)
        if price_str is not None or price_cents is not None:
            data["price_cents"] = _parse_price_cents(price_cents, price_str)

    set_clauses = []
    params: dict = {"id": product_id}
    for key, value in data.items():
        if key in ALLOWED_UPDATE_FIELDS and value is not None:
            set_clauses.append(f"{key} = :{key}")
            params[key] = value

    if not set_clauses:
        raise AppError(code="BAD_REQUEST", status_code=400, message="没有提供要修改的数据")

    db.execute(
        text(f"UPDATE products SET {', '.join(set_clauses)} WHERE id = :id AND is_deleted = 0"),
        params,
    )
    db.commit()


def create_product(db: Session, seller_id: int, data: ProductCreate) -> int:
    price_cents = _parse_price_cents(data.price_cents, data.price)
    try:
        result = db.execute(
            text(
                """
                INSERT INTO products
                    (seller_id, category_id, title, price_cents, description, contact_info, status)
                VALUES
                    (:seller_id, :category_id, :title, :price_cents, :description, :contact_info, 'on_sale')
                """
            ),
            {
                "seller_id": seller_id,
                "category_id": data.category_id,
                "title": data.title.strip(),
                "price_cents": price_cents,
                "description": data.description.strip(),
                "contact_info": data.contact_info.strip(),
            },
        )
        product_id = int(result.lastrowid)

        for index, img_url in enumerate(data.images):
            cleaned_url = str(img_url).strip()
            if not cleaned_url:
                continue
            db.execute(
                text(
                    """
                    INSERT INTO product_images
                        (product_id, image_url, file_size_bytes, mime_type, sort_order)
                    VALUES (:product_id, :image_url, 100000, 'image/jpeg', :sort_order)
                    """
                ),
                {"product_id": product_id, "image_url": cleaned_url, "sort_order": index + 1},
            )

        db.commit()
        return product_id
    except AppError:
        db.rollback()
        raise
    except Exception as exc:
        db.rollback()
        raise AppError(
            code="INTERNAL_ERROR", status_code=500, message="商品发布失败，请检查分类和输入信息"
        ) from exc
