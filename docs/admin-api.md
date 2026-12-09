# 管理后台 API 接口契约（第一版）

适用项目：CampusTrading；后端管理员模块。依据已合并的 `db/init/01_schema.sql`、现有管理页面，以及成员 7 实现的共享认证与数据库层。路径与治理规则为本次实现契约，前端成员 6、业务成员 8/9/10 和数据库成员 11 联调时共同确认，不等同于早期候选接口已获正式需求签字。

## 1. 接入方式

将本模块放入 `backend/app/modules/admin/`，保留已有 `__init__.py`。在 `backend/app/api/v1/router.py` 的导入区加入 `from app.modules.admin import router as admin_router`，在聚合器中加入 `api_router.include_router(admin_router.router, prefix="/admin")`。不要删除原有 auth、user、product 或其他已挂载路由。无新增 Python 依赖；不执行 `create_all()`、不重建数据库。现有 `users`、`products`、`lost_found_items`、`errands` 和 `admin_audit_logs` 表必须存在。

全部接口前缀 `/api/v1/admin`，必须发送 `Authorization: Bearer <access_token>`。JWT 由已有认证模块签发，每次请求查询 `users` 并校验活跃状态及 `role=admin`。不能通过请求体指定操作管理员 ID。

成功响应：`{"code":"SUCCESS","message":"ok","data":...}`；写操作 message 为“操作成功”。失败沿用公共异常处理器。所有资源 ID 和外键以十进制字符串返回，路径 ID 为 1 至 2^64-1 的整数；时间为 UTC ISO 8601；金额使用整数分。

## 2. 接口清单

| 方法 | 路径（省略 `/api/v1/admin`） | 说明 |
| --- | --- | --- |
| GET | `/users` | 用户分页列表 |
| GET | `/users/{user_id}` | 用户详情 |
| PATCH | `/users/{user_id}/status` | 普通用户封禁、解封 |
| GET | `/products` | 商品分页列表 |
| GET | `/products/{resource_id}` | 商品详情 |
| PATCH | `/products/{resource_id}/status` | 商品治理 |
| GET | `/lost-found` | 失物招领分页列表 |
| GET | `/lost-found/{resource_id}` | 失物招领详情 |
| PATCH | `/lost-found/{resource_id}/status` | 失物招领治理 |
| GET | `/errands` | 跑腿分页列表 |
| GET | `/errands/{resource_id}` | 跑腿详情 |
| PATCH | `/errands/{resource_id}/status` | 跑腿治理 |

### 2.1 分页查询

通用参数：`page`（默认 1，范围 1–1000000），`page_size`（默认 20，范围 1–100），`keyword`（可选，最长 100 字符）；按 `created_at DESC, id DESC` 排序。用户 keyword 搜索用户名、昵称、手机号；商品搜索标题及卖家昵称；失物搜索名称、地点和发布者昵称；跑腿搜索起点、终点、描述和发布者昵称。关键字作为 SQLAlchemy 参数绑定，LIKE 通配符按字面转义。

用户列表还支持 `role=user|admin`、`is_active=true|false`。三类内容列表还支持 `moderation_status=normal|taken_down`、`include_deleted=true|false`（默认 false；true 包括已逻辑删除记录）。没有分页内统计之外的业务状态筛选；如前端需要进一步筛选，与业务负责人确认后增加。

响应 `data`：

```json
{"page":1,"page_size":20,"total":5,"items":[]}
```

示例：`GET /api/v1/admin/users?role=user&is_active=true&page=1&page_size=20`。

### 2.2 用户管理

用户列表、详情和状态修改的单项 DTO：`id`、`username`、`nickname`、`phone`、`role`、`is_active`、`banned_at`、`banned_reason`、`created_at`、`updated_at`。不返回密码哈希、JWT 或密钥。

封禁请求：

```json
{"is_active":false,"reason":"发布违规信息"}
```

解封请求：

```json
{"is_active":true,"reason":"人工复核通过"}
```

`is_active` 必须为 JSON 布尔值；`reason` 去除首尾空格后长度 1–255，所有写操作均要求原因。封禁时填充 `banned_at`、`banned_reason`；解封时清空两字段。账号已处于目标状态返回 409。禁止通过此 HTTP 接口变更任何管理员账号状态（包括本人），管理员账号的受控运维操作需另行确认。这比仅保护最后一名活跃管理员更保守，可避免管理端自锁。没有授予管理员角色的公开接口。

### 2.3 内容治理

通用 DTO：`id`、`owner_id`、`owner_nickname`、`status`、`moderation_status`、`taken_down_reason`、`taken_down_at`、`is_deleted`、`deleted_at`、`deleted_by`、`created_at`、`updated_at`。

| 模块 | 额外字段 |
| --- | --- |
| 商品 | `seller_id`, `seller_name`, `title`, `description`, `price_cents`, `category_id` |
| 失物招领 | `publisher_id`, `publisher_nickname`, `item_type`, `item_name`, `location`, `description` |
| 跑腿 | `publisher_id`, `publisher_nickname`, `accepter_id`（可为 null）, `start_location`, `end_location`, `fee_cents`, `item_desc` |

写接口请求：

```json
{"action":"take_down","reason":"内容违规"}
```

`action` 仅允许 `take_down`、`restore`、`soft_delete`。

| 操作 | 前置条件 | 变更 |
| --- | --- | --- |
| take_down | 未删除，治理状态 normal | `moderation_status=taken_down`，设置原因及 UTC 时间 |
| restore | 未删除，治理状态 taken_down | `moderation_status=normal`，清空下架时间和原因 |
| soft_delete | 未删除 | `is_deleted=true`，填充 `deleted_at`、`deleted_by` |

不修改业务 `status` 或业务时间字段，不执行物理 DELETE，不支持恢复已逻辑删除资源；管理详情可读取已删除记录。对进行中（`in_progress`）或待确认（`pending_confirm`）的跑腿任务拒绝下架及删除（409），避免中断双方履约；可恢复尚未删除的已下架任务。需要强制中止、退款或其他履约干预时必须先明确业务规则。内容详情不额外返回联系方式、图片文件等数据，图片审核若需单独展示由相应业务模块对接。

## 3. 权限和错误码

| HTTP | 语义 |
| --- | --- |
| 401 | 未登录、令牌无效或过期 |
| 403 | 普通用户、封禁账号、自停用或修改管理员状态 |
| 404 | 指定用户或资源不存在（`USER_NOT_FOUND` / `NOT_FOUND`） |
| 409 | 非法状态流转（`INVALID_STATE_TRANSITION`） |
| 422 | 字段、枚举、路径 ID、分页校验失败 |
| 500 | 未知数据库错误、审计插入或事务失败；不向客户端暴露 SQL |

## 4. 审计与事务

`AdminAuditLog` 映射现有 `admin_audit_logs`；审计记录含 `admin_id`、`target_type`、`target_id`、`action`、`before_snapshot`、`after_snapshot`、`reason`、`client_ip`、`created_at`。资源类别为 user/product/lost_found/errand，动作符合现有枚举。快照只记录 ID、角色或业务/治理状态及必要时间，不记录密码、令牌、手机号或完整业务正文。原因字段不应填写任何秘密或联系方式。来源 IP 从可信 ASGI client 获取，不直接相信任意转发请求头。

写路由在一个外层 UoW 内完成目标行加锁读取、状态校验、更新、审计插入、DTO 与统一响应校验、JSONResponse 构造；然后提交。任何异常均回滚。Repository 不自行提交。当前实现采用固定表的 SQLAlchemy Core 投影查询，复用 User ORM，避免复制尚未统一的其他业务 ORM；待成员 8/9/10 统一公开 Service 后可进一步替换为组合 Service，不改变接口契约。

注意：v1.3.2 规范要求将失败事件写入独立短事务，但现有 `admin_audit_logs` 没有 `outcome` 字段，当前只能持久化成功事件；拒绝或失败的已进入写用例的操作写普通脱敏运行日志，不伪造成功审计。成员 11 需确认迁移（加入 outcome/error_code 等字段、扩充 CLI 初始化动作）并实现独立失败事件后才能达到完整审计验收。审计表当前不提供后台查询 API（原规范未批准）。生产运行账号应仅获得审计表 INSERT/SELECT 权限，不能 UPDATE/DELETE；现有数据库级宽泛 GRANT 需在部署前由成员 11 收紧为逐表权限。初始管理员使用现有开发账号 `admin01`，受控生产初始化流程仍需另行验收。

## 5. 测试

从 backend 目录运行：

```powershell
.\.venv\Scripts\python.exe -m pytest tests/test_admin.py -v
```

14 项隔离测试使用 SQLite 内存库、独立测试密钥、真实管理路由和依赖，不接触 MySQL。包括三类资源治理、普通用户/封禁用户访问拒绝、管理员自锁保护、审计失败回滚、分页与输入校验。

真实 MySQL 测试复用已有 `tests/test_auth_integration.py` 的 `client` 外层事务与 Savepoint fixture，仅适用于本地开发库。要求 `id=1` 的 admin01 活跃，存在三类正常未删除业务记录，跑腿至少有一条 pending/completed 记录。测试结束后回滚数据；自增 ID 可能产生间隔。先备份或使用独立开发库，不在共享或生产数据库运行。

```powershell
$env:RUN_MYSQL_INTEGRATION = "1"
.\.venv\Scripts\python.exe -m pytest tests/test_admin_mysql.py tests/test_auth_integration.py -v
Remove-Item Env:RUN_MYSQL_INTEGRATION
```

本包新增 6 项 MySQL 测试（含参数化），未在真实 MySQL 执行；已有认证集成测试 13 项也应一起验收。

## 6. 前端和业务模块协作

成员 6 使用已有 Axios `request.js`，例如 `request.get('/admin/users', { params: { page: 1, page_size: 20 } }).then(r => r.data)`，列表赋值 `data.items`，分页使用 `data.total`；写操作用 `request.patch('/admin/users/' + id + '/status', { is_active: false, reason })`。现有页面需替换空数组绑定、添加操作按钮、原因确认与 401/403/409 错误处理。不得仅依据前端 role 判断授权，后端始终验证。

成员 8/9/10 仍需保证公共业务列表、详情和写操作对 `is_deleted`、`moderation_status` 及封禁账号执行一致约束，使用统一 Session 和认证；管理员模块本身不修改他们的路由及业务逻辑。正式联调需验证下架/恢复/删除确实同步到公共页面，并验证跨用户普通业务操作权限。未完成这些整合前不可作为生产版发布。
