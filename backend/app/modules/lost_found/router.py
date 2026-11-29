from typing import Annotated

from fastapi import APIRouter, File, Form, Path, Query, Response, UploadFile
from pydantic import AfterValidator

from app.core.response import ApiResponse, success_response
from app.modules.lost_found import image_upload, service
from app.modules.lost_found.dependencies import CurrentUserId, OptionalUserId, SessionDep
from app.modules.lost_found.schema import (
    Contact,
    Description,
    ItemName,
    ItemType,
    Location,
    LostFoundCreate,
    LostFoundFilters,
    LostFoundItem,
    LostFoundPage,
    LostFoundUpdate,
    PersonalLostFoundItem,
    PersonalLostFoundPage,
)

router = APIRouter()
personal_router = APIRouter()


def validate_item_id(value: str) -> str:
    if int(value) > 2**64 - 1:
        raise ValueError("ID exceeds the unsigned BIGINT range")
    return value


ItemId = Annotated[str, Path(pattern=r"^[1-9][0-9]{0,19}$"), AfterValidator(validate_item_id)]
_not_found = {"model": ApiResponse[None], "description": "失物信息不存在或不可见"}
_auth_errors = {401: {"model": ApiResponse[None], "description": "请先登录"}}
_owner_only = {"model": ApiResponse[None], "description": "仅发布者可以访问"}
_personal_detail_errors = {**_auth_errors, 403: _owner_only, 404: _not_found}
_update_errors = {
    **_personal_detail_errors,
    409: {"model": ApiResponse[None], "description": "信息已完结或违规下架"},
}


@router.get("", response_model=ApiResponse[LostFoundPage], summary="浏览和搜索失物招领")
def list_lost_found_items(
    filters: Annotated[LostFoundFilters, Query()],
    session: SessionDep,
) -> ApiResponse[LostFoundPage]:
    return success_response(service.list_items(session, filters))


@router.get("/mine", include_in_schema=False)
@personal_router.get(
    "",
    response_model=ApiResponse[PersonalLostFoundPage],
    summary="查看本人发布的失物信息",
    responses=_auth_errors,
)
def list_my_lost_found_items(
    filters: Annotated[LostFoundFilters, Query()],
    user_id: CurrentUserId,
    session: SessionDep,
) -> ApiResponse[PersonalLostFoundPage]:
    return success_response(service.list_personal_items(session, filters, user_id))


@personal_router.get(
    "/{item_id}",
    response_model=ApiResponse[PersonalLostFoundItem],
    summary="查看本人失物详情和下架原因",
    responses=_personal_detail_errors,
)
def get_my_lost_found_item(
    item_id: ItemId,
    user_id: CurrentUserId,
    session: SessionDep,
) -> ApiResponse[PersonalLostFoundItem]:
    return success_response(service.get_personal_item(session, int(item_id), user_id))


@router.post(
    "",
    status_code=201,
    response_model=ApiResponse[LostFoundItem],
    summary="发布寻物或拾物信息",
    responses=_auth_errors,
)
def create_lost_found_item(
    payload: LostFoundCreate,
    user_id: CurrentUserId,
    session: SessionDep,
) -> ApiResponse[LostFoundItem]:
    return success_response(service.create_item(session, user_id, payload))


@router.post(
    "/with-image",
    status_code=201,
    response_model=ApiResponse[LostFoundItem],
    summary="发布带照片的寻物或拾物信息",
    responses={
        **_auth_errors,
        413: {"model": ApiResponse[None], "description": "文件超过 5 MB"},
        415: {"model": ApiResponse[None], "description": "无效或不支持的图片格式"},
    },
)
def create_lost_found_item_with_image(
    user_id: CurrentUserId,
    session: SessionDep,
    item_type: Annotated[ItemType, Form()],
    item_name: Annotated[ItemName, Form()],
    location: Annotated[Location, Form()],
    contact_info: Annotated[Contact, Form()],
    description: Annotated[Description, Form()],
    image: Annotated[UploadFile, File()],
) -> ApiResponse[LostFoundItem]:
    payload = LostFoundCreate(
        item_type=item_type,
        item_name=item_name,
        location=location,
        contact_info=contact_info,
        description=description,
    )
    return success_response(
        service.create_item(session, user_id, payload, image=image_upload.validate(image.file))
    )


@router.get(
    "/{item_id}/image",
    response_class=Response,
    summary="查看公开失物照片",
    responses={
        200: {"content": dict.fromkeys(image_upload.CONTENT_TYPES.values(), {})},
        404: _not_found,
    },
)
def get_lost_found_image(item_id: ItemId, session: SessionDep) -> Response:
    content, content_type = service.get_item_image(session, int(item_id))
    return Response(
        content,
        media_type=content_type,
        headers={"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"},
    )


@router.get(
    "/{item_id}",
    response_model=ApiResponse[LostFoundItem],
    summary="查看失物招领公开详情",
    responses={404: _not_found},
    openapi_extra={"security": [{}]},
)
def get_lost_found_item(
    item_id: ItemId,
    user_id: OptionalUserId,
    session: SessionDep,
) -> ApiResponse[LostFoundItem]:
    return success_response(
        service.get_item(session, int(item_id), show_contact=user_id is not None)
    )


@router.patch(
    "/{item_id}",
    response_model=ApiResponse[LostFoundItem],
    summary="修改本人未完结的信息",
    responses={
        400: {"model": ApiResponse[None], "description": "缺少待修改字段"},
        **_update_errors,
    },
)
def edit_lost_found_item(
    item_id: ItemId,
    payload: LostFoundUpdate,
    user_id: CurrentUserId,
    session: SessionDep,
) -> ApiResponse[LostFoundItem]:
    return success_response(service.edit_item(session, int(item_id), user_id, payload))


@router.patch(
    "/{item_id}/resolve",
    response_model=ApiResponse[LostFoundItem],
    summary="线下归还后确认完结",
    responses=_update_errors,
)
def resolve_lost_found_item(
    item_id: ItemId,
    user_id: CurrentUserId,
    session: SessionDep,
) -> ApiResponse[LostFoundItem]:
    return success_response(service.resolve_item(session, int(item_id), user_id))
