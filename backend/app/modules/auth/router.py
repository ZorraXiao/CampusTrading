from fastapi import APIRouter, status

from app.core.dependencies import SessionDep
from app.core.response import ApiResponse, success_response
from app.modules.auth.schema import (
    AuthData,
    LoginRequest,
    RegisterRequest,
)
from app.modules.auth.service import AuthService

router = APIRouter(tags=["Auth"])


@router.post(
    "/register",
    response_model=ApiResponse[AuthData],
    status_code=status.HTTP_201_CREATED,
    summary="用户注册",
)
def register(
    payload: RegisterRequest,
    db: SessionDep,
):
    result = AuthService(db).register(payload)

    return success_response(
        data=result,
        message="注册成功",
    )


@router.post(
    "/login",
    response_model=ApiResponse[AuthData],
    summary="用户登录",
)
def login(
    payload: LoginRequest,
    db: SessionDep,
):
    result = AuthService(db).login(payload)

    return success_response(
        data=result,
        message="登录成功",
    )
