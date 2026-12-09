from datetime import datetime, timezone
from typing import Any

from sqlalchemy.orm import Session

from app.core.exceptions import AppError
from app.modules.admin.repository import AdminRepository, Resource
from app.modules.admin.schema import AdminPage, AdminUserData, ModerationRequest, UserStatusRequest


def utc_now() -> datetime:
    # Existing MySQL DATETIME(3) stores UTC without a timezone offset.
    return datetime.now(timezone.utc).replace(tzinfo=None)


def conflict(message: str) -> AppError:
    return AppError("INVALID_STATE_TRANSITION", 409, message)


def snapshot(row, fields: tuple[str, ...]) -> dict[str, Any]:
    result = {}
    for name in fields:
        value = row[name]
        if isinstance(value, datetime):
            value = (
                value.replace(tzinfo=timezone.utc).isoformat().replace("+00:00", "Z")
                if value.tzinfo is None
                else value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")
            )
        elif value is not None and (name == "id" or name.endswith("_by")):
            value = str(value)
        result[name] = value
    return result


USER_SNAPSHOT = ("id", "role", "is_active", "banned_at")
CONTENT_SNAPSHOT = (
    "id",
    "status",
    "moderation_status",
    "taken_down_at",
    "is_deleted",
    "deleted_at",
    "deleted_by",
)


def user_status_values(row, actor_id: int, payload: UserStatusRequest) -> dict:
    if row["id"] == actor_id:
        raise AppError("FORBIDDEN", 403, "不能修改自己的账号状态")
    # Conservative policy: no HTTP management of administrator accounts.
    # This prevents accidental or concurrent last-admin lockout.
    if row["role"] == "admin":
        raise AppError("FORBIDDEN", 403, "管理员账号状态须通过受控运维流程管理")
    if bool(row["is_active"]) == payload.is_active:
        raise conflict("账号已经处于目标状态")
    return {
        "is_active": payload.is_active,
        "banned_at": None if payload.is_active else utc_now(),
        "banned_reason": None if payload.is_active else payload.reason,
    }


def moderation_values(resource: Resource, row, actor_id: int, payload: ModerationRequest) -> dict:
    if row["is_deleted"]:
        raise conflict("已删除资源不可再次治理")
    action = payload.action
    if (
        action in {"take_down", "soft_delete"}
        and resource.target_type == "errand"
        and row["status"] in {"in_progress", "pending_confirm"}
    ):
        raise conflict("进行中或待确认跑腿任务暂不支持下架或删除，避免中断履约")
    if action == "take_down":
        if row["moderation_status"] != "normal":
            raise conflict("资源已经下架")
        return {
            "moderation_status": "taken_down",
            "taken_down_at": utc_now(),
            "taken_down_reason": payload.reason,
        }
    if action == "restore":
        if row["moderation_status"] != "taken_down":
            raise conflict("仅违规下架资源可恢复")
        return {"moderation_status": "normal", "taken_down_at": None, "taken_down_reason": None}
    if action == "soft_delete":
        return {"is_deleted": True, "deleted_at": utc_now(), "deleted_by": actor_id}
    raise AppError("BAD_REQUEST", 400, "不支持的治理操作")


class AdminService:
    """Admin use cases. The router owns the outer UoW; no commit here."""

    def __init__(self, db: Session):
        self.repository = AdminRepository(db)

    def list_users(self, **kwargs) -> AdminPage[AdminUserData]:
        total, rows = self.repository.list_users(**kwargs)
        return AdminPage[AdminUserData](
            page=kwargs["page"],
            page_size=kwargs["page_size"],
            total=total,
            items=[AdminUserData.model_validate(dict(row)) for row in rows],
        )

    def get_user(self, user_id: int) -> AdminUserData:
        row = self.repository.get_user(user_id)
        if row is None:
            raise AppError("USER_NOT_FOUND", 404, "用户不存在")
        return AdminUserData.model_validate(dict(row))

    def set_user_status(
        self, user_id: int, actor_id: int, payload: UserStatusRequest, client_ip: str | None
    ):
        row = self.repository.get_user(user_id, lock=True)
        if row is None:
            raise AppError("USER_NOT_FOUND", 404, "用户不存在")
        values = user_status_values(row, actor_id, payload)
        self.repository.change_user(user_id, values)
        after = self.repository.get_user(user_id, lock=True)
        result = AdminUserData.model_validate(dict(after))
        self.repository.add_audit(
            admin_id=actor_id,
            target_type="user",
            target_id=user_id,
            action="unban_user" if payload.is_active else "ban_user",
            before_snapshot=snapshot(row, USER_SNAPSHOT),
            after_snapshot=snapshot(after, USER_SNAPSHOT),
            reason=payload.reason,
            client_ip=client_ip,
        )
        return result

    def list_content(self, resource: Resource, **kwargs):
        total, rows = self.repository.list_content(resource, **kwargs)
        return AdminPage[resource.dto](
            page=kwargs["page"],
            page_size=kwargs["page_size"],
            total=total,
            items=[resource.dto.model_validate(dict(row)) for row in rows],
        )

    def get_content(self, resource: Resource, item_id: int):
        row = self.repository.get_content(resource, item_id)
        if row is None:
            raise AppError("NOT_FOUND", 404, "资源不存在")
        return resource.dto.model_validate(dict(row))

    def moderate(
        self,
        resource: Resource,
        item_id: int,
        actor_id: int,
        payload: ModerationRequest,
        client_ip: str | None,
    ):
        row = self.repository.get_content(resource, item_id, lock=True)
        if row is None:
            raise AppError("NOT_FOUND", 404, "资源不存在")
        values = moderation_values(resource, row, actor_id, payload)
        self.repository.change_content(resource, item_id, values)
        after = self.repository.get_content(resource, item_id, lock=True)
        result = resource.dto.model_validate(dict(after))
        self.repository.add_audit(
            admin_id=actor_id,
            target_type=resource.target_type,
            target_id=item_id,
            action=payload.action,
            before_snapshot=snapshot(row, CONTENT_SNAPSHOT),
            after_snapshot=snapshot(after, CONTENT_SNAPSHOT),
            reason=payload.reason,
            client_ip=client_ip,
        )
        return result
