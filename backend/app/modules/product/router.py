from fastapi import APIRouter, Query, HTTPException
from app.core.response import ApiResponse, success_response
from .schema import ProductListData, ProductDetailData, ProductOffShelfData, ProductUpdate, ProductCreate
from .service import get_products_from_db, get_product_detail, SessionLocal, off_shelf_product, update_product, create_product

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

@router.put("/{product_id}/off-shelf", response_model=ApiResponse[ProductOffShelfData])
async def off_shelf(product_id: int):
    db = SessionLocal()
    try:
        success, msg = off_shelf_product(db, product_id)
        if not success:
            raise HTTPException(status_code=400, detail=msg)
        return success_response(data=ProductOffShelfData(id=product_id, status="off_shelf"), message=msg)
    finally:
        db.close()

@router.put("/{product_id}", response_model=ApiResponse[dict])
async def edit_product(product_id: int, payload: ProductUpdate):
    db = SessionLocal()
    try:
        # 把 pydantic 模型转成字典，排除掉没传的字段
        data = payload.model_dump(exclude_unset=True)
        success, msg = update_product(db, product_id, data)
        if not success:
            raise HTTPException(status_code=400, detail=msg)
        return success_response(message=msg)
    finally:
        db.close()

@router.post("", response_model=ApiResponse[dict])
async def publish_product(payload: ProductCreate):
    db = SessionLocal()
    try:
        # 暂时写死用户 ID 为 2（林同学），等成员7的登录做完后，改为从 Token 获取
        seller_id = 2 
        success, result = create_product(db, seller_id, payload)
        if not success:
            raise HTTPException(status_code=500, detail=result)
        return success_response(data={"id": result}, message="发布成功")
    finally:
        db.close()