# 失物招领后端模块

成员 9 负责寻物和拾物的发布、查询、修改、个人中心和完结。模块复用团队的统一响应与错误处理，读写 `lost_found_items`，并通过 `users` 取得发布者昵称。

## 接口

| 方法 | 路径 | 权限 |
|---|---|---|
| GET | `/api/v1/lost-found` | 公开大厅 |
| GET | `/api/v1/lost-found/{item_id}` | 公开详情。未完结记录的联系方式仅对登录用户返回 |
| POST | `/api/v1/lost-found` | 登录后发布 |
| POST | `/api/v1/lost-found/with-image` | 登录后带图发布 |
| GET | `/api/v1/lost-found/{item_id}/image` | 查看公开记录的照片 |
| PATCH | `/api/v1/lost-found/{item_id}` | 发布者修改未完结且未下架的记录 |
| PATCH | `/api/v1/lost-found/{item_id}/resolve` | 发布者确认完结 |
| GET | `/api/v1/users/me/lost-found` | 本人发布列表 |
| GET | `/api/v1/users/me/lost-found/{item_id}` | 本人发布详情 |

旧预览可继续使用 `GET /api/v1/lost-found/mine`。本人列表和详情包含发布者自己的下架记录及原因。下架或完结后返回空联系方式，已逻辑删除的记录在两类查询中都隐藏。

完结使用一条带条件的 `UPDATE`，匹配发布者、可见性和未完结状态，同时写入状态和完结时间。同一记录重复完结返回 `409`，非发布者操作返回 `403`，不存在或已删除返回 `404`。

## 图片字段

无图时继续发送 JSON，`image_url` 可省略或传 `null`。带图时调用 `/with-image`，提交 `multipart/form-data`，包含 `item_type`、`item_name`、`location`、`contact_info`、`description` 和一个文件字段 `image`。浏览器应自行生成 multipart 的 `Content-Type` 与分隔符。成员 5 可以把发布页已选择的文件交给 `FormData`，并直接使用返回的 `image_url` 展示图片。

每条信息可上传一张 JPEG、PNG 或 WebP 静态图片，最大 5 MB、2000 万像素。图片和信息写入同一条记录。图片可在公开列表、详情和完结记录中查看，违规下架或逻辑删除后原图片地址返回 `404`。

## 初始化 MySQL

从仓库的 `db/` 目录运行。已有团队开发库可以直接从第 2 步开始。完整启动方法见仓库的 `db/README.md`。

1. 本地有 Docker Desktop 时，先打开它，复制 `.env.example` 为 `.env`，再运行 `docker compose up -d --wait`。
2. 在团队的建表脚本执行后，给每个尚未启用图片的开发库执行一次 `migrations/01_lost_found_images.sql`。使用 Docker 时依次运行以下两条命令，`mysql` 会提示输入 `.env` 中配置的数据库 root 密码。

```powershell
docker compose cp migrations/01_lost_found_images.sql mysql:/tmp/01_lost_found_images.sql
docker compose exec mysql mysql -u root -p -e "SOURCE /tmp/01_lost_found_images.sql"
```

使用本机 MySQL 时，登录后用 `SOURCE` 执行同一个 SQL 文件即可。迁移为原表添加可空的图片字段，已有失物记录继续可查询。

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

回归测试使用临时 SQLite，覆盖分页与筛选、本人操作权限、下架与完结后的隐私、有图和无图发布、无效文件、发布失败回滚和同时完结。联调时需先应用上面的 MySQL 迁移，再使用团队会话和认证验证主应用。
