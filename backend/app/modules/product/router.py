from fastapi import APIRouter, Query
from app.core.response import ApiResponse, success_response
from .schema import ProductListData
from .service import get_products_from_db  # 导入刚才新建的 service

router = APIRouter()

@router.get("", response_model=ApiResponse[ProductListData])
async def get_products(
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=100)
):
    # 调用数据库查询逻辑
    data = get_products_from_db(page, page_size)
    return success_response(data=data)