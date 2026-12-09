from pydantic import BaseModel, ConfigDict, model_validator

from app.modules.auth.schema import Nickname, Phone


class UserUpdateRequest(BaseModel):
    """个人资料修改请求。"""

    model_config = ConfigDict(extra="forbid")

    nickname: Nickname | None = None
    phone: Phone | None = None

    @model_validator(mode="after")
    def validate_update(self) -> "UserUpdateRequest":
        if not self.model_fields_set:
            raise ValueError("至少需要提供一个修改字段")

        for field in self.model_fields_set:
            if getattr(self, field) is None:
                raise ValueError(f"{field} 不允许为空")

        return self
