# 统一认证与个人资料接口契约

> 适用项目：CampusTrading · `/api/v1`
> 适用阶段：统一认证与数据库基础设施整合（第一批交付）
> 维护：后端负责人（成员 7），数据库协作（成员 11）

## 1. 接口清单

| 方法 | 路径 | 认证 | 成功状态 | 功能 |
| --- | --- | --- | --- | --- |
| POST | `/api/v1/auth/register` | 无 | 201 | 注册普通用户并签发访问令牌 |
| POST | `/api/v1/auth/login` | 无 | 200 | 用户登录并签发访问令牌 |
| GET | `/api/v1/users/me` | Bearer | 200 | 获取当前登录用户资料 |
| PATCH | `/api/v1/users/me` | Bearer | 200 | 修改当前登录用户资料 |

接口基础地址（本地）：`http://127.0.0.1:8000`；Swagger：`http://127.0.0.1:8000/docs`。

统一响应为 `{ "code": "SUCCESS", "message": "ok", "data": ... }`，失败时返回真实 HTTP 状态码与统一错误结构。JSON 字段采用 snake_case；BIGINT 用户 ID 对外使用十进制字符串。数据库时间使用 UTC。

## 2. 注册

`POST /api/v1/auth/register`

请求示例（仅供本地开发测试，用户名及手机号须未被使用）：

```json
{
  "username": "integration_demo",
  "nickname": "联调用户",
  "phone": "13900000123",
  "password": "ExampleOnly123!"
}
```

| 字段 | 类型 | 必填 | 校验 |
| --- | --- | --- | --- |
| username | string | 是 | 去除首尾空白后 3–32 字符，唯一 |
| nickname | string | 是 | 去除首尾空白后 1–20 字符 |
| phone | string | 是 | 11 位手机号，正则 `^1[3-9][0-9]{9}$`，唯一 |
| password | string | 是 | 8–64 字符，不自动裁剪 |

`confirmPassword` 属于前端确认字段，不应发送。用户角色由服务端固定为 `user`，账号初始启用；不得由前端指定角色、账号状态或 ID。当前注册 Schema 默认忽略额外字段，前端仍须只发送上述字段。用户名及手机号重复均返回 409，数据库唯一约束负责最终并发冲突检查。手机号当前只校验格式和唯一性，未实现短信验证，不代表已验证号码所有权。

成功返回 201，`data` 结构与登录成功一致；注册完成后可以直接建立前端登录状态。

## 3. 登录

`POST /api/v1/auth/login`

```json
{
  "username": "lin_stu",
  "password": "本地初始化时输入的测试密码"
}
```

用户名去除首尾空白后长度 3–32；密码长度 1–64（登录兼容范围，不是新注册密码规则）。用户名不存在或密码错误统一返回 401；密码正确但账号已封禁返回 403。

成功响应示例（注册也使用同一 data 结构）：

```json
{
  "code": "SUCCESS",
  "message": "登录成功",
  "data": {
    "access_token": "<实际签发的JWT>",
    "token_type": "bearer",
    "expires_in": 7200,
    "user": {
      "id": "2",
      "username": "lin_stu",
      "nickname": "林同学",
      "phone": "13800000002",
      "avatar_url": "/static/avatars/default.png",
      "role": "user",
      "is_active": true
    }
  }
}
```

`expires_in` 单位为秒；默认有效期为 120 分钟，可由服务端配置调整。头像路径为数据库默认值示例，头像资源是否可访问取决于后续静态资源配置。响应不返回密码或密码哈希。

## 4. 当前用户资料

### 4.1 查询

`GET /api/v1/users/me`

请求头：`Authorization: Bearer <access_token>`。

成功返回 200，`data` 为第 3 节中的 `user` 对象（无 token 外层）。用户身份只能由服务端验证令牌后取得，不接受查询参数中的用户 ID 作为身份依据。

### 4.2 修改

`PATCH /api/v1/users/me`

```json
{
  "nickname": "修改后的昵称",
  "phone": "13900000124"
}
```

两个字段均可选，但至少提供一个；显式 `null`、空对象、非法字段（如 `role`、`id`、`is_active`）返回 422。昵称及手机号规则同注册；手机号被其他用户占用返回 409。成功返回 200，`data` 是更新后的完整公开用户对象。当前不支持通过该接口修改用户名、密码、头像或角色。

## 5. 认证与错误处理

所有需登录接口使用 `Authorization: Bearer <access_token>`。访问令牌由 HS256 签发，服务端校验签名、有效期、类型与用户 ID，并从数据库读取当前用户角色及启用状态。不要使用前端传入的 user ID、role 或旧版 `X-User-Id` 作为认证依据。

| HTTP | code（当前约定） | 场景 |
| --- | --- | --- |
| 401 | UNAUTHENTICATED | 错误账号密码、未登录、无效/过期 token、用户不存在 |
| 403 | FORBIDDEN | 封禁账号、权限不足 |
| 409 | CONFLICT | 用户名/手机号重复 |
| 422 | VALIDATION_ERROR | 请求参数校验失败 |
| 500 | INTERNAL_ERROR | 未处理的服务端异常 |

前端应依据 HTTP 状态及 `code` 处理失败，`message` 用于显示，不依赖中文文案做分支判断。受保护接口的 HTTP 401 应清理过期登录状态并跳转登录页；登录接口自身的 401 应作为表单错误处理，避免反复跳转。403 不应自动视为登录过期。

本阶段没有刷新令牌、服务端主动注销或密码修改接口。退出登录是清除客户端登录状态；已签发令牌通常仍有效至过期（或账号被封禁、密钥变化等）。不得声称客户端注销即撤销 JWT。正式部署必须使用 HTTPS，避免在日志、截图及代码中暴露 token 或密码。

## 6. 前端成员接入说明

仓库已有 `frontend/src/utils/request.js`（自动附加 Bearer，返回响应 body）、`frontend/src/stores/auth.js`（Pinia 登录状态）。建议新增 `frontend/src/api/auth.js`、`frontend/src/api/user.js`，继续复用现有请求封装，不另建 Axios 实例。

```javascript
// auth.js（接入示例，按实际项目组织）
import request from '@/utils/request'

export const login = (payload) =>
  request.post('/auth/login', payload, { skipAuth: true }).then(res => res.data)

export const register = (payload) =>
  request.post('/auth/register', payload, { skipAuth: true }).then(res => res.data)
```

```javascript
// user.js
import request from '@/utils/request'

export const getProfile = () =>
  request.get('/users/me').then(res => res.data)

export const updateProfile = (payload) =>
  request.patch('/users/me', payload).then(res => res.data)
```

在登录或注册成功后调用 `authStore.setAuth(data)`；个人资料获取或修改成功后调用 `authStore.updateUserInfo(data)`。登录成功按现有路由守卫及安全的站内 redirect 回跳。页面初始化时，对已有 token 的登录状态可通过 `/users/me` 验证。注册页面密码最低长度改为 8，确认密码只在前端校验。管理后台角色判断只用于 UI 显隐，最终权限必须由后端执行。

上述 JS 为接入示例，尚未替前端成员修改代码。接入时核对 `request.js` 的登录失败拦截行为，必要时单独处理登录接口的 401。

## 7. 业务模块共享依赖（成员 8、9、10）

```python
from app.core.dependencies import (
    AdminUser,
    CurrentUser,
    OptionalUser,
    SessionDep,
)
```

| 依赖 | 类型及语义 |
| --- | --- |
| SessionDep | 请求级 SQLAlchemy Session |
| CurrentUser | 已认证且启用的 User ORM 对象；匿名访问返回 401 |
| OptionalUser | User 或 None；无 token 可匿名，提供无效 token 则拒绝 |
| AdminUser | 已认证、启用且角色为 admin 的 User |

```python
@router.post("")
def create_item(payload: CreateRequest, user: CurrentUser, db: SessionDep):
    return success_response(data=ItemService(db).create(payload, user.id))
```

此示例中的 `CreateRequest`、`ItemService` 为业务模块自身实现，不是公共模块提供的类。所有业务写操作还须校验资源所有权及业务状态；`CurrentUser` 仅验证身份，不自动保证用户有权修改指定资源。

- 成员 8：移除商品发布写死的 seller_id；编辑、下架校验所有权；接入共享 Session。
- 成员 9：将失物招领临时 Session/认证依赖绑定到共享依赖；保留发布者权限校验；按现有路由契约注册普通与个人路由。
- 成员 10：移除 `X-User-Id`；统一 Engine、Session、Base 与 User 模型；保留跑腿状态和参与者权限校验。
- 成员 11：维护数据库环境、测试账号及迁移脚本，协助真实数据库联调。

这些模块的实际整合尚未完成，不能因公共认证接口已实现而认为业务写接口已受到保护。整合前不得将当前应用暴露到公网。

## 8. 联调验收

- 正常注册、登录、查询及修改资料；检查 MySQL 持久化。
- 重复用户名/手机号、错误密码、空更新、非法字段、无效/过期令牌。
- 封禁用户登录及持有旧 token 的请求均被拒绝；普通用户不得执行管理员操作。
- 双账号验证商品、失物招领、跑腿的资源所有权与状态流转。
- 刷新页面后校验登录状态，退出登录后清除本地状态。

当前第一批手动注册、登录及个人资料操作已由开发者确认通过；全量默认回归为 99 passed、13 skipped。真实 MySQL 集成测试的独立执行结果仍待确认，前端接入与业务模块整合待验收。
