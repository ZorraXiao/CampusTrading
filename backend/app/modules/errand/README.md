# 跑腿服务后端模块（Errand）

> 负责成员：成员 10  
> 对应阶段：阶段三跑腿后端开发、阶段四跑腿接口联调与测试、阶段五跑腿后端模块报告  
> 技术栈：FastAPI + SQLAlchemy 2 + PyMySQL + MySQL 8.0

本模块实现校园交易平台跑腿业务的后端接口，覆盖任务发布、大厅检索、详情、接单、确认送达、确认完成，以及“我的发布”“我的接单任务”两类个人管理列表。模块基于仓库已有的 `db/init/01_schema.sql` 和 `db/init/02_seed.sql` 开发，不修改任何数据库脚本或公共后端文件。

---

## 1. 业务状态流转

| 前置状态 | 操作者 | 动作 | 成功后状态 | 关键时间字段 |
|---|---|---|---|---|
| 待接单 `pending` | 其他已登录用户 | 接单 | 进行中 `in_progress` | `accepted_at` |
| 进行中 `in_progress` | 接单人 | 确认送达 | 待确认 `pending_confirm` | `delivered_at` |
| 待确认 `pending_confirm` | 发布者 | 确认完成 | 已完成 `completed` | `completed_at` |

规则：

- 同一任务并发接单只有一人成功，其余返回 `409 ERRAND_ALREADY_ACCEPTED`。
- 禁止接取自己发布的任务（服务层拦截 + 数据库 `chk_errands_no_self_accept` 兜底）。
- 接单人不能自行完成，发布者不能跳过“送达”直接完成。
- 已完成任务对所有人隐藏发布者联系方式。
- 任务大厅只展示 `pending` 与 `in_progress`；`pending_confirm`、`completed` 进入个人管理列表。
- 违规下架（`moderation_status = taken_down`）与逻辑删除（`is_deleted = 1`）的任务不对外展示。

---

## 2. 目录结构

```text
backend/app/modules/errand/
├── __init__.py
├── README.md            # 本文件
├── requirements.txt     # 模块单独依赖（不改公共 requirements）
├── database.py          # DATABASE_URL、UTC 会话、Session/Depends
├── models.py            # errands ORM + users 最小只读映射
├── schemas.py           # 请求/响应/分页 Schema
├── repository.py        # 查询、分页、原子状态更新
├── service.py           # 业务规则、权限、隐私、状态流转
├── dependencies.py      # 临时身份依赖（X-User-Id）
└── router.py            # /errands 路由
```

测试位于 `backend/tests/test_errand_api.py`（按项目 README 的模块测试约定放置）。

---

## 3. 接口清单

统一前缀：`/api/v1`；本模块 Router 只声明相对路径，由聚合层以 `/errands` 前缀挂载。  
响应统一为 `{ "code": ..., "message": ..., "data": ... }`；外部 ID 为字符串，金额单位为分，时间为 UTC ISO 8601（`Z` 结尾）。

| 方法 | 路径 | 认证 | 成功状态 | 说明 |
|---|---|---|---|---|
| GET | `/api/v1/errands` | 否 | 200 | 任务大厅，仅待接单/进行中 |
| POST | `/api/v1/errands` | 是 | 201 | 发布跑腿任务 |
| GET | `/api/v1/errands/mine` | 是 | 200 | 我的发布（含历史状态） |
| GET | `/api/v1/errands/accepted` | 是 | 200 | 我的接单任务（含历史） |
| GET | `/api/v1/errands/{errand_id}` | 可选 | 200 | 任务详情 |
| POST | `/api/v1/errands/{errand_id}/accept` | 是 | 200 | 接单 |
| POST | `/api/v1/errands/{errand_id}/deliver` | 是 | 200 | 接单人确认送达 |
| POST | `/api/v1/errands/{errand_id}/complete` | 是 | 200 | 发布者确认完成 |

> 静态路由 `/mine`、`/accepted` 声明在 `/{errand_id}` 之前，避免被路径参数误匹配。

### 3.1 任务大厅

查询参数：

| 参数 | 类型 | 默认值 | 约束 |
|---|---|---|---|
| `page` | int | 1 | ≥ 1 |
| `page_size` | int | 20 | 1–100 |
| `keyword` | str | — | ≤ 100，匹配起点、终点、物品说明 |
| `status` | enum | — | 仅 `pending` / `in_progress`，其他值返回 422 |
| `sort` | enum | `created_at` | `created_at` / `id` |
| `order` | enum | `desc` | `asc` / `desc` |

分页响应：

```json
{
  "code": "SUCCESS",
  "message": "ok",
  "data": {
    "page": 1,
    "page_size": 20,
    "total": 2,
    "items": [
      {
        "id": "302",
        "publisher": {"id": "3", "nickname": "周同学", "avatar_url": "..."},
        "accepter": {"id": "2", "nickname": "林同学", "avatar_url": "..."},
        "start_location": "西区打印店",
        "end_location": "一教 105 教室",
        "fee_cents": 300,
        "item_desc": "帮忙取已打印好的实验报告两份。",
        "status": "in_progress",
        "accepted_at": "2026-11-22T09:20:00.000Z",
        "created_at": "2026-11-22T09:05:00.000Z"
      }
    ]
  }
}
```

大厅与个人列表不返回 `contact_info`。

### 3.2 发布跑腿

请求体（`Content-Type: application/json`，拒绝额外字段）：

| 字段 | 类型 | 必填 | 约束 |
|---|---|---|---|
| `start_location` | str | 是 | 1–100 字符，自动去首尾空白 |
| `end_location` | str | 是 | 1–100 字符 |
| `fee_cents` | int | 是 | > 0 且 ≤ 10,000,000（单位：分） |
| `item_desc` | str | 是 | 1–1000 字符 |
| `contact_info` | str | 否 | 1–100 字符；省略时使用当前用户资料中的手机号快照 |

示例：

```json
{
  "start_location": "北门菜鸟驿站",
  "end_location": "梅园 5 栋楼下",
  "fee_cents": 500,
  "item_desc": "代取中号快递一个，18点前送达即可。"
}
```

创建成功返回 `201` 与任务详情（发布者本人可见联系方式）。

### 3.3 任务详情

- 公开可访问，未登录也可查看任务信息。
- `contact_info` 可见规则：
  - 发布者或接单人：可见；
  - 其他登录用户、访客：不可见（`null`）；
  - 任务状态为 `completed`：所有人均不可见（`null`）。
- 任务不存在、已删除、已违规下架：`404 ERRAND_NOT_FOUND`。

### 3.4 接单 / 确认送达 / 确认完成

- **接单**：仅 `pending` 且未被接取的任务可接；发布者本人接单返回 `403 FORBIDDEN`；重复接单返回 `409 ERRAND_ALREADY_ACCEPTED`。
- **确认送达**：仅该任务接单人、且状态为 `in_progress`；成功后变为 `pending_confirm`。
- **确认完成**：仅该任务发布者、且状态为 `pending_confirm`；成功后变为 `completed`，联系方式对所有角色隐藏。
- 状态不满足时统一返回 `409 INVALID_STATE_TRANSITION`。

三个动作均通过带条件的原子 `UPDATE` 完成，避免并发下重复流转：

```sql
UPDATE errands
SET accepter_id = :uid, status = 'in_progress', accepted_at = :now
WHERE id = :id
  AND is_deleted = 0
  AND moderation_status = 'normal'
  AND status = 'pending'
  AND accepter_id IS NULL
  AND publisher_id <> :uid;
```

### 3.5 我的发布 / 我的接单任务

| 接口 | 数据范围 | 排序 |
|---|---|---|
| `/errands/mine` | `publisher_id` 为当前用户 | `created_at` 倒序 |
| `/errands/accepted` | `accepter_id` 为当前用户 | `accepted_at` 倒序 |

均支持 `page`、`page_size`，可选 `status`（四种状态之一）。已完成记录作为历史保留。

---

## 4. 身份认证（临时方案）

当前认证模块 `app/modules/auth` 尚未实现，本模块暂时通过请求头确定当前用户：

```http
X-User-Id: 2
```

校验逻辑：

- 缺少、格式非法或用户不存在：`401 UNAUTHENTICATED`
- 用户已被封禁：`403 FORBIDDEN`

该方案仅用于阶段三本地联调，不符合《API 通用规范》的生产身份来源要求。成员 7 完成 JWT Bearer 认证后，只需替换 [dependencies.py](dependencies.py) 中的 `get_current_user` / `get_optional_user`，Service 无需改动。

---

## 5. 错误码

| HTTP | code | 场景 |
|---|---|---|
| 401 | `UNAUTHENTICATED` | 未携带有效身份 |
| 403 | `FORBIDDEN` | 账号停用、非接单人送达、非发布者完成、自接单 |
| 404 | `ERRAND_NOT_FOUND` | 任务不存在、已删除或已违规下架 |
| 409 | `ERRAND_ALREADY_ACCEPTED` | 任务已被其他同学接取 |
| 409 | `INVALID_STATE_TRANSITION` | 当前状态不允许该操作 |
| 422 | `VALIDATION_ERROR` | 请求参数类型、格式、长度、枚举或额外字段不合法 |

---

## 6. 数据库对应关系

本模块直接复用数据库设计，不新增或修改 SQL：

| 内容 | 位置 |
|---|---|
| `errands` 建表、索引、外键、CHECK 约束 | `db/init/01_schema.sql` 第 190–262 行 |
| 禁止自接单约束 | `db/init/01_schema.sql` 第 226 行 |
| 状态与时间一致性约束 | `db/init/01_schema.sql` 第 227–251 行 |
| 跑腿测试数据 301–304 | `db/init/02_seed.sql` 第 51–57 行 |
| 并发抢单原子 SQL 验证 | `db/scripts/verify_db.sql` 第 137–173 行 |

ORM 字段见 [models.py](models.py)。`users` 在本模块中仅做最小只读映射（昵称、头像、手机号、状态），待成员 7 提供共享用户模型后可替换。

---

## 7. 依赖与配置

模块依赖见 [requirements.txt](requirements.txt)：

```text
sqlalchemy==2.1.9
pymysql==1.2.4
cryptography==50.0.2
```

安装：

```powershell
cd backend
.\.venv\Scripts\python.exe -m pip install -r app/modules/errand/requirements.txt
```

数据库连接：

- 读取环境变量 `DATABASE_URL`；
- 未设置时使用本地开发默认值，与 `db/.env.example` 一致：

```dotenv
DATABASE_URL=mysql+pymysql://campus_app:campus_dev_123456@127.0.0.1:3306/campus_trading_platform?charset=utf8mb4
```

建连后会执行 `SET time_zone = '+00:00'`，保证 `DATETIME(3)` 按 UTC 读写。

---

## 8. 接入主应用（成员 7）

本模块不修改公共聚合路由。成员 7 在 `app/api/v1/router.py` 中增加：

```python
from app.modules.errand.router import router as errand_router

api_router.include_router(errand_router, prefix="/errands")
```

聚合路由已挂载在 `/api/v1` 下，因此最终路径为 `/api/v1/errands`。

接入检查清单：

1. 将 [requirements.txt](requirements.txt) 中的 3 个依赖合并进 `backend/requirements.txt` 与 `requirements-dev.txt`（由成员 7 统一维护）。
2. 按上面代码注册 Router，不要在模块内再重复添加 `/api/v1`。
3. 将 [dependencies.py](dependencies.py) 中的临时 `X-User-Id` 依赖替换为成员 7 的 JWT 认证依赖。
4. 运行 `pytest -q`、`ruff check .`，并确认主应用 `/docs` 出现 Errands 分组。

---

## 9. 测试与验收

```powershell
cd backend

# 跑腿模块测试
.\.venv\Scripts\python.exe -m pytest tests/test_errand_api.py -v

# 全量测试
.\.venv\Scripts\python.exe -m pytest -q

# 代码检查
.\.venv\Scripts\python.exe -m ruff format --check .
.\.venv\Scripts\python.exe -m ruff check .
```

当前结果：

- 跑腿模块测试 11 个，全量测试 29 个，全部通过；
- Ruff 格式与静态检查通过。

> 测试使用内存 SQLite，不会写入 MySQL；真实数据库验收前，需先执行 `db/scripts/reset_local_mysql.sql`、`db/init/01_schema.sql`、`db/init/02_seed.sql`。

测试覆盖：

- 大厅仅展示待接单/进行中、关键词与状态筛选、分页参数校验；
- 详情联系方式的访客/他人/发布者/接单人/已完成可见性；
- 发布默认联系方式、字段校验、额外字段拒绝；
- 未登录 401、封禁账号 403；
- 接单成功、重复接单 409、自接单 403；
- 送达与完成的状态流转、越权 403、状态冲突 409；
- 我的发布、我的接单任务与状态筛选。

真实并发抢单还可用数据库脚本验证：

```powershell
cd db

# Docker 环境
docker compose up -d
Get-Content scripts/verify_db.sql -Raw | docker compose exec -T mysql mysql -ucampus_app -pcampus_dev_123456 campus_trading_platform

# 本机 MySQL 环境
cmd /c 'mysql -u campus_app -pcampus_dev_123456 campus_trading_platform < scripts\verify_db.sql'
```

---

## 10. 边界与待确认事项

- 本模块只负责跑腿用户侧接口；管理员对跑腿内容的“违规下架/删除”属于成员 7 的管理后台范围。
- 接口路径 `/api/v1/errands...` 与字段为本模块草案，合并前需成员 7 在正式接口清单中确认。
- “参与前隐藏联系方式”已按原型建议实现为仅发布者/接单人可见；如团队最终改为所有登录用户可见，只需调整 `service._contact_for`。
- 费用上限暂定 10,000,000 分（10 万元），如需求确认其他范围需同步 Schema 与前端校验。
- 物品说明摘要未单独新增字段，列表直接展示 `item_desc`，避免擅自扩展已冻结接口。
- 临时 `X-User-Id` 认证必须在正式联调前替换为成员 7 的 JWT 认证。
