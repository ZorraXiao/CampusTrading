from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
from .schema import ProductItem, ProductListData, ProductDetailData, ProductCreate

#根据docker-compose.yml提取配置
DATABASE_URL = "mysql+pymysql://campus_app:campus_dev_123456@127.0.0.1:3306/campus_trading_platform"

engine = create_engine(DATABASE_URL, pool_pre_ping=True)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

def get_products_from_db(page: int, page_size: int) -> ProductListData:
    db = SessionLocal()
    try:
        #查总数
        count_sql = text("""
            SELECT COUNT(*) FROM products 
            WHERE is_deleted = 0 AND moderation_status = 'normal' AND status = 'on_sale'
        """)
        total = db.execute(count_sql).scalar() or 0

        #分页查数据（关联用户表和分类表）
        offset = (page - 1) * page_size
        query_sql = text("""
            SELECT p.id, p.title, p.price_cents, p.status, 
                   u.nickname AS seller_name, 
                   c.name AS category_name
            FROM products p
            JOIN users u ON p.seller_id = u.id
            JOIN product_categories c ON p.category_id = c.id
            WHERE p.is_deleted = 0 AND p.moderation_status = 'normal' AND p.status = 'on_sale'
            ORDER BY p.created_at DESC
            LIMIT :limit OFFSET :offset
        """)
        result = db.execute(query_sql, {"limit": page_size, "offset": offset}).mappings().all()

        # 转换数据
        items = []
        for row in result:
            items.append(ProductItem(
                id=row["id"],
                title=row["title"],
                price=f"{row['price_cents'] / 100:.2f}",  # 2500 分变 "25.00" 元
                category_name=row["category_name"],
                seller_name=row["seller_name"],
                status=row["status"]
            ))

        return ProductListData(page=page, page_size=page_size, total=total, items=items)
    finally:
        db.close()

def get_product_detail(db, product_id: int):
    # 查商品基本信息
    sql = text("""
        SELECT p.*, u.nickname AS seller_name, c.name AS category_name
        FROM products p
        JOIN users u ON p.seller_id = u.id
        JOIN product_categories c ON p.category_id = c.id
        WHERE p.id = :id AND p.is_deleted = 0
    """)
    row = db.execute(sql, {"id": product_id}).mappings().first()
    
    if not row:
        return None # 商品不存在
        
    # 查商品图片（按 sort_order 排序）
    img_sql = text("SELECT image_url FROM product_images WHERE product_id = :id ORDER BY sort_order ASC")
    imgs = db.execute(img_sql, {"id": product_id}).scalars().all()

    # 按照需求文档：如果商品已下架或违规，隐藏联系方式
    contact = row["contact_info"]
    if row["status"] == 'off_shelf' or row["moderation_status"] == 'taken_down':
        contact = None

    return ProductDetailData(
        id=row["id"],
        title=row["title"],
        price=f"{row['price_cents'] / 100:.2f}",
        category_name=row["category_name"],
        seller_name=row["seller_name"],
        description=row["description"],
        contact_info=contact,
        status=row["status"],
        images=imgs
    )

def off_shelf_product(db, product_id: int):
    # 检查商品是否存在且没被删除
    check_sql = text("SELECT status FROM products WHERE id = :id AND is_deleted = 0")
    row = db.execute(check_sql, {"id": product_id}).first()
    if not row:
        return False, "商品不存在"
    
    # 更新状态和下架时间
    update_sql = text("""
        UPDATE products 
        SET status = 'off_shelf', off_shelf_at = NOW()
        WHERE id = :id
    """)
    db.execute(update_sql, {"id": product_id})
    db.commit()
    return True, "下架成功"

def update_product(db, product_id: int, data: dict):
    # 先把前端传的 price(元) 转成 price_cents(分)
    if "price" in data and data["price"] is not None:
        data["price_cents"] = int(float(data.pop("price")) * 100)
    
    # 动态拼接 SQL (只更新传了值的字段)
    set_clauses = []
    params = {"id": product_id}
    for key, value in data.items():
        if value is not None:
            set_clauses.append(f"{key} = :{key}")
            params[key] = value
            
    if not set_clauses:
        return False, "没有提供要修改的数据"
        
    sql = text(f"UPDATE products SET {', '.join(set_clauses)} WHERE id = :id AND is_deleted = 0")
    result = db.execute(sql, params)
    db.commit()
    return True, "修改成功"

def create_product(db, seller_id: int, data: ProductCreate):
    try:
        price_cents = int(float(data.price) * 100)
        
        #插入商品主表
        sql = text("""
            INSERT INTO products (seller_id, category_id, title, price_cents, description, contact_info, status)
            VALUES (:seller_id, :category_id, :title, :price_cents, :description, :contact_info, 'on_sale')
        """)
        result = db.execute(sql, {
            "seller_id": seller_id,
            "category_id": data.category_id,
            "title": data.title,
            "price_cents": price_cents,
            "description": data.description,
            "contact_info": data.contact_info
        })
        # 获取刚插入的商品 ID
        product_id = result.lastrowid
        
        #插入图片表,至少一张
        if data.images:
            for index, img_url in enumerate(data.images):
                img_sql = text("""
                    INSERT INTO product_images (product_id, image_url, file_size_bytes, mime_type, sort_order)
                    VALUES (:product_id, :image_url, 100000, 'image/jpeg', :sort_order)
                """)
                # sort_order 从 1 开始，1 是封面
                db.execute(img_sql, {"product_id": product_id, "image_url": img_url, "sort_order": index + 1})
        
        db.commit() # 一起提交事务
        return True, product_id
    except Exception as e:
        db.rollback() # 只要有一个出错，全部回滚
        print(f"发布失败: {e}")
        return False, str(e)