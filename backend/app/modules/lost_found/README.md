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

在已有数据库上执行迁移前，先确认照片字段和约束。两列应为允许空值的 `varchar(32)` 和 `mediumblob`，并有启用的 `chk_lost_found_image` 约束。若只存在部分定义，先与数据库负责人核对该环境的迁移记录。

```sql
SHOW COLUMNS FROM campus_trading_platform.lost_found_items
WHERE Field IN ('image_content_type', 'image_data');

SELECT ENFORCED FROM information_schema.TABLE_CONSTRAINTS
WHERE TABLE_SCHEMA = 'campus_trading_platform'
  AND TABLE_NAME = 'lost_found_items'
  AND CONSTRAINT_NAME = 'chk_lost_found_image';
```

## 主应用接入

普通路由和个人路由均由 `app/api/v1/router.py` 挂载。模块使用团队的 `SessionDep`、`CurrentUser` 和 `OptionalUser`，写入由公共事务工作单元提交。发布者 ID 从已认证用户获取，编辑和完结仍须通过本模块的发布者权限与状态检查。

按 [后端开发指南](../../../README.md) 配置 `DATABASE_URL` 和 `JWT_SECRET_KEY`，执行图片迁移后启动主应用。通过 [统一认证接口](../../../../docs/auth-api.md) 注册并登录，受保护请求使用登录返回的 Bearer 令牌。

## 本地测试

以下命令在 `backend/` 目录运行，使用项目的 Python 虚拟环境。

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest -q tests/test_lost_found_api.py
```

回归测试使用临时 SQLite，覆盖分页与筛选、本人操作权限、下架与完结后的隐私、有图和无图发布、无效文件、发布失败回滚和同时完结。使用完成迁移的本地 MySQL，可设置 `RUN_MYSQL_INTEGRATION=1`，运行 `pytest -q tests/test_lost_found_mysql.py` 验证主应用、真实登录及图片读写。

## 系统联调数据

在本地开发库导入团队种子数据，执行图片迁移，并按团队说明初始化测试账号。启动后端后，在 `backend/` 目录运行以下命令。端口按本机实际启动端口填写。脚本向本机 API 提交测试记录，密码由终端提示输入。

```powershell
python -m scripts.seed_lost_found_demo --port 8000
```

在页面搜索 `成员9联调#1` 即可定位本批次的数据。

| 发布者 | 记录 | 初始状态 | 验收用途 |
| --- | --- | --- | --- |
| `lin_stu` | 蓝色校园卡 | 待认领，有测试照片 | 查看图片，编辑或完结，使用 `zhou_stu` 验证跨账号权限 |
| `zhou_stu` | 黑色折叠伞 | 寻找中，无照片 | 验证寻物分类、搜索和无图详情 |
| `lin_stu` | 已找回的钥匙 | 已完结，无照片 | 验证联系方式隐藏及完结记录不可修改 |

同批次再次运行会复用已有记录。需要一套全新可操作的数据时，传入 `--batch 2` 或其他新批次号。
