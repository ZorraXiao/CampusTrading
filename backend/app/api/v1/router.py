from fastapi import APIRouter

from app.modules.admin import router as admin_router
from app.modules.auth import router as auth_router
from app.modules.product import router as product_router
from app.modules.user import router as user_router

api_router = APIRouter()

api_router.include_router(
    auth_router.router,
    prefix="/auth",
)

api_router.include_router(
    user_router.router,
    prefix="/users",
)

api_router.include_router(
    product_router.router,
    prefix="/products",
    tags=["二手商品"],
)

api_router.include_router(
    admin_router.router,
    prefix="/admin",
)
