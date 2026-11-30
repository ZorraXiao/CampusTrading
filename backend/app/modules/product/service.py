from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
from .schema import ProductItem, ProductListData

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