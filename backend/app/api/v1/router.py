from fastapi import APIRouter
from app.modules.product import router as product_router
api_router = APIRouter()
api_router.include_router(product_router.router, prefix="/products", tags=["二手商品"])