from fastapi import APIRouter

from app.core.dependencies import CurrentUser, SessionDep
from app.core.response import ApiResponse, success_response
from app.modules.auth.schema import UserPublic
from app.modules.user.schema import UserUpdateRequest
from app.modules.user.service import UserService

router = APIRouter(tags=["Users"])


@router.get(
    "/me",
    response_model=ApiResponse[UserPublic],
    summary="获取当前用户资料",
)
def get_profile(
    user: CurrentUser,
    db: SessionDep,
):
    result = UserService(db).get_profile(user)

    return success_response(data=result)


@router.patch(
    "/me",
    response_model=ApiResponse[UserPublic],
    summary="修改当前用户资料",
)
def update_profile(
    payload: UserUpdateRequest,
    user: CurrentUser,
    db: SessionDep,
):
    result = UserService(db).update_profile(user, payload)

    return success_response(
        data=result,
        message="个人资料修改成功",
    )
