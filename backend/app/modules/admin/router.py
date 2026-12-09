import ipaddress
import logging
from typing import Annotated, Literal

from fastapi import APIRouter, Path, Query, Request
from fastapi.responses import JSONResponse

from app.core.dependencies import AdminUser, SessionDep
from app.core.response import ApiResponse, success_response
from app.db.uow import UnitOfWork
from app.modules.admin.repository import ERRAND, LOST_FOUND, PRODUCT
from app.modules.admin.schema import (
    AdminErrandData,
    AdminLostFoundData,
    AdminPage,
    AdminProductData,
    AdminUserData,
    ModerationRequest,
    ModerationStatus,
    UserStatusRequest,
)
from app.modules.admin.service import AdminService

router = APIRouter(tags=["Admin"])
logger = logging.getLogger(__name__)
ResourceId = Annotated[int, Path(gt=0, le=2**64 - 1)]
Page = Annotated[int, Query(ge=1, le=1000000)]
PageSize = Annotated[int, Query(ge=1, le=100)]
Keyword = Annotated[str | None, Query(max_length=100)]


def client_ip(request: Request) -> str | None:
    if request.client is None:
        return None
    try:
        return str(ipaddress.ip_address(request.client.host))
    except ValueError:
        return None


def write_response(
    db, response_model, operation, *, actor_id: int, target_type: str, target_id: int
):
    try:
        with UnitOfWork(db):
            result = operation()
            # Validate and serialize the complete envelope before the UoW commits.
            envelope = response_model(code="SUCCESS", message="操作成功", data=result)
            response = JSONResponse(content=envelope.model_dump(mode="json"))
        return response
    except Exception as exc:
        # Existing audit table has no outcome field. Failed attempts are logged,
        # never inserted as misleading successful audit events.
        logger.warning(
            "Admin write rejected/failed | actor=%s target=%s:%s error=%s",
            actor_id,
            target_type,
            target_id,
            type(exc).__name__,
        )
        raise


@router.get("/users", response_model=ApiResponse[AdminPage[AdminUserData]])
def list_users(
    admin: AdminUser,
    db: SessionDep,
    page: Page = 1,
    page_size: PageSize = 20,
    keyword: Keyword = None,
    role: Literal["user", "admin"] | None = None,
    is_active: bool | None = None,
):
    return success_response(
        data=AdminService(db).list_users(
            page=page, page_size=page_size, keyword=keyword, role=role, is_active=is_active
        )
    )


@router.get("/users/{user_id}", response_model=ApiResponse[AdminUserData])
def get_user(user_id: ResourceId, admin: AdminUser, db: SessionDep):
    return success_response(data=AdminService(db).get_user(user_id))


@router.patch("/users/{user_id}/status", response_model=ApiResponse[AdminUserData])
def set_user_status(
    user_id: ResourceId,
    payload: UserStatusRequest,
    request: Request,
    admin: AdminUser,
    db: SessionDep,
):
    return write_response(
        db,
        ApiResponse[AdminUserData],
        lambda: AdminService(db).set_user_status(user_id, admin.id, payload, client_ip(request)),
        actor_id=admin.id,
        target_type="user",
        target_id=user_id,
    )


@router.get("/products", response_model=ApiResponse[AdminPage[AdminProductData]])
def list_product(
    admin: AdminUser,
    db: SessionDep,
    page: Page = 1,
    page_size: PageSize = 20,
    keyword: Keyword = None,
    moderation_status: ModerationStatus | None = None,
    include_deleted: bool = False,
):
    return success_response(
        data=AdminService(db).list_content(
            PRODUCT,
            page=page,
            page_size=page_size,
            keyword=keyword,
            moderation_status=moderation_status,
            include_deleted=include_deleted,
        )
    )


@router.get("/products/{resource_id}", response_model=ApiResponse[AdminProductData])
def get_product(resource_id: ResourceId, admin: AdminUser, db: SessionDep):
    return success_response(data=AdminService(db).get_content(PRODUCT, resource_id))


@router.patch("/products/{resource_id}/status", response_model=ApiResponse[AdminProductData])
def moderate_product(
    resource_id: ResourceId,
    payload: ModerationRequest,
    request: Request,
    admin: AdminUser,
    db: SessionDep,
):
    return write_response(
        db,
        ApiResponse[AdminProductData],
        lambda: AdminService(db).moderate(
            PRODUCT, resource_id, admin.id, payload, client_ip(request)
        ),
        actor_id=admin.id,
        target_type=PRODUCT.target_type,
        target_id=resource_id,
    )


@router.get("/lost-found", response_model=ApiResponse[AdminPage[AdminLostFoundData]])
def list_lost_found(
    admin: AdminUser,
    db: SessionDep,
    page: Page = 1,
    page_size: PageSize = 20,
    keyword: Keyword = None,
    moderation_status: ModerationStatus | None = None,
    include_deleted: bool = False,
):
    return success_response(
        data=AdminService(db).list_content(
            LOST_FOUND,
            page=page,
            page_size=page_size,
            keyword=keyword,
            moderation_status=moderation_status,
            include_deleted=include_deleted,
        )
    )


@router.get("/lost-found/{resource_id}", response_model=ApiResponse[AdminLostFoundData])
def get_lost_found(resource_id: ResourceId, admin: AdminUser, db: SessionDep):
    return success_response(data=AdminService(db).get_content(LOST_FOUND, resource_id))


@router.patch("/lost-found/{resource_id}/status", response_model=ApiResponse[AdminLostFoundData])
def moderate_lost_found(
    resource_id: ResourceId,
    payload: ModerationRequest,
    request: Request,
    admin: AdminUser,
    db: SessionDep,
):
    return write_response(
        db,
        ApiResponse[AdminLostFoundData],
        lambda: AdminService(db).moderate(
            LOST_FOUND, resource_id, admin.id, payload, client_ip(request)
        ),
        actor_id=admin.id,
        target_type=LOST_FOUND.target_type,
        target_id=resource_id,
    )


@router.get("/errands", response_model=ApiResponse[AdminPage[AdminErrandData]])
def list_errand(
    admin: AdminUser,
    db: SessionDep,
    page: Page = 1,
    page_size: PageSize = 20,
    keyword: Keyword = None,
    moderation_status: ModerationStatus | None = None,
    include_deleted: bool = False,
):
    return success_response(
        data=AdminService(db).list_content(
            ERRAND,
            page=page,
            page_size=page_size,
            keyword=keyword,
            moderation_status=moderation_status,
            include_deleted=include_deleted,
        )
    )


@router.get("/errands/{resource_id}", response_model=ApiResponse[AdminErrandData])
def get_errand(resource_id: ResourceId, admin: AdminUser, db: SessionDep):
    return success_response(data=AdminService(db).get_content(ERRAND, resource_id))


@router.patch("/errands/{resource_id}/status", response_model=ApiResponse[AdminErrandData])
def moderate_errand(
    resource_id: ResourceId,
    payload: ModerationRequest,
    request: Request,
    admin: AdminUser,
    db: SessionDep,
):
    return write_response(
        db,
        ApiResponse[AdminErrandData],
        lambda: AdminService(db).moderate(
            ERRAND, resource_id, admin.id, payload, client_ip(request)
        ),
        actor_id=admin.id,
        target_type=ERRAND.target_type,
        target_id=resource_id,
    )
