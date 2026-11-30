from fastapi import APIRouter, Query, HTTPException
from app.core.response import ApiResponse, success_response
from .schema import ProductListData, ProductDetailData
from .service import get_products_from_db, get_product_detail, SessionLocal

router = APIRouter()

# 商品列表接口
@router.get("", response_model=ApiResponse[ProductListData])
async def get_products(
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=100)
):
    # 调用数据库查询逻辑
    data = get_products_from_db(page, page_size)
    return success_response(data=data)


# 商品详情接口
@router.get("/{product_id}", response_model=ApiResponse[ProductDetailData])
async def get_product(product_id: int):
    # 获取数据库连接
    db = SessionLocal()
    try:
        # 调用 service 中的详情查询逻辑
        data = get_product_detail(db, product_id)
        
        # 查不到返回 404
        if not data:
            raise HTTPException(status_code=404, detail="商品不存在或已失效")
            
        return success_response(data=data)
    finally:
        #关闭数据库连接
        db.close()