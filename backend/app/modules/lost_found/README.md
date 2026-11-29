# 失物招领后端模块

成员 9 负责寻物和拾物的发布、查询、修改、个人中心和完结。模块复用团队的统一响应与错误处理，读写 `lost_found_items`，并通过 `users` 取得发布者昵称。

## 接口

| 方法 | 路径 | 权限 |
|---|---|---|
| GET | `/api/v1/lost-found` | 公开大厅 |
| GET | `/api/v1/lost-found/{item_id}` | 公开详情。未完结记录的联系方式仅对登录用户返回 |
| POST | `/api/v1/lost-found` | 登录后发布 |
| PATCH | `/api/v1/lost-found/{item_id}` | 发布者修改未完结且未下架的记录 |
| PATCH | `/api/v1/lost-found/{item_id}/resolve` | 发布者确认完结 |
| GET | `/api/v1/users/me/lost-found` | 本人发布列表 |
| GET | `/api/v1/users/me/lost-found/{item_id}` | 本人发布详情 |

旧预览可继续使用 `GET /api/v1/lost-found/mine`。本人列表和详情包含发布者自己的下架记录及原因。下架或完结后返回空联系方式，已逻辑删除的记录在两类查询中都隐藏。

完结使用一条带条件的 `UPDATE`，匹配发布者、可见性和未完结状态，同时写入状态和完结时间。同一记录重复完结返回 `409`，非发布者操作返回 `403`，不存在或已删除返回 `404`。

## 图片字段

成员 5 的发布页会发送可选的 `image_url`。当前建表脚本缺少失物图片字段，提交时可省略该字段或传 `null`，响应中的 `image_url` 为 `null`。选择图片后提交会收到 `422` 和明确提示。图片上传入口、存储及数据库字段由前端和数据库负责人确认后接入。

## 主应用接入

成员 7 在现有 `/api/v1` 聚合路由中挂载两个导出的子路由。`/users/me` 如已由统一个人中心路由管理，可在相应位置挂载，确保最终路径与上表一致。

```python
from app.modules.lost_found.router import personal_router, router

api_router.include_router(router, prefix="/lost-found", tags=["失物招领"])
api_router.include_router(personal_router, prefix="/users/me/lost-found", tags=["我的失物"])
```

将 `get_lost_found_session` 绑定到团队的每请求数据库会话，将 `get_optional_user_id` 绑定到公共 Bearer 认证。认证依赖在无凭证时返回 `None`，验证成功且账号有效时返回该用户的整数 ID。独立测试通过依赖覆盖注入临时会话和测试身份。

## 本地测试

以下命令在 `backend/` 目录运行，使用项目的 Python 虚拟环境。

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt -r app/modules/lost_found/requirements.txt
.\.venv\Scripts\python.exe -m pytest -q tests/test_lost_found_api.py
```

回归测试覆盖分页与筛选、本人操作权限、下架与完结后的隐私、无图片发布、发布失败回滚和同时完结。模块测试使用临时 SQLite。正式联调还需要验证 MySQL 会话、认证和前端页面。
