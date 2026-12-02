# 个人中心 ·「我的商品」前端实现说明

> - **适用工程**：`CampusTrading-mainV3`
> - **实现范围**：个人中心 →「我的发布」→「我的商品」Tab
> - **实现日期**：2026-12-02
> - **实现方式**：纯前端 + 本地 Mock 数据；不接现有商品接口，不修改后端与数据库
> - **权限范围**：普通用户进入个人商品管理；管理员引导到后台商品管理

---

## 1. 修改和新增的文件

### 1.1 修改的文件

| 文件 | 地址 | 修改内容 |
| --- | --- | --- |
| `MyPostsView.vue` | `CampusTrading-mainV3/frontend/src/views/profile/MyPostsView.vue` | 在「我的商品」Tab 中引入 `MyProductList`，替换原来的固定空状态 |

### 1.2 新增的文件

| 文件 | 地址 | 作用 |
| --- | --- | --- |
| `MyProductList.vue` | `CampusTrading-mainV3/frontend/src/views/profile/MyProductList.vue` | 「我的商品」列表、状态筛选、分页、查看/编辑/下架/重新上架、权限门禁 |
| `myProductsMock.js` | `CampusTrading-mainV3/frontend/src/views/profile/myProductsMock.js` | 本地商品假数据；本地编辑、下架、重新上架函数 |

### 1.3 未修改的文件

| 文件 | 原因 |
| --- | --- |
| `frontend/src/views/profile/ProfileView.vue` | 按需求不修改个人中心首页 |
| `frontend/src/views/products/productApi.js` | 不接现有商品接口 |
| `backend/**` | 按要求不修改后端 |
| `db/**` | 按要求不修改数据库 |
| `docs/二手交易前端接入说明与接口契约.md` | 按要求不修改原契约文档 |

> 本次没有新增路由；«我的商品»仍位于 `/profile/posts` 的「我的商品」Tab。

---

## 2. 实现过程

### 2.1 权限判断

在 `MyProductList.vue` 中读取 `useAuthStore()`：

| 登录状态 / 角色 | 页面行为 |
| --- | --- |
| 未登录 | 显示“请先登录后查看我的商品”，提供「去登录」 |
| `role === 'admin'` | 显示管理员权限提示；`onMounted` 直接 `router.replace('/admin/products')` 引导到后台商品管理 |
| 普通用户（`role === 'user'`）且有用户 ID | 加载当前用户自己的商品 |
| 已登录但缺少用户 ID | 显示“登录信息不完整，请重新登录” |

说明：

- 管理员不会看到个人商品列表，也不会看到普通用户的编辑/下架按钮；
- 普通用户只能看到 `seller_id` 等于当前登录用户 ID 的 Mock 商品；
- `/profile/posts` 本身在路由中已是 `requiresAuth: true`，未登录会被路由守卫拦截；
- 当前登录页尚未接通真实认证，联调演示需要手动写入演示登录态（见第 6 节）。

### 2.2 本地 Mock 数据

`myProductsMock.js` 中预置了 7 条商品：

- 6 条属于用户 2（林同学）：101、103、105、106、107、108；
- 1 条属于用户 3（周同学）：102；
- 覆盖状态：
  - 在售（`on_sale` + `moderation_status=normal`）；
  - 已下架（`off_shelf`）；
  - 违规下架（`moderation_status=taken_down`）。

字段按契约组织：

```json
{
  "id": "101",
  "seller_id": "2",
  "seller_name": "林同学",
  "category_id": 1,
  "category_name": "书籍教材",
  "title": "软件工程导论（第六版）九成新",
  "price_cents": 2500,
  "description": "课本干净无涂画……",
  "contact_info": "13800000002",
  "status": "on_sale",
  "moderation_status": "normal",
  "cover_image_url": "/illustrations/campus-desk-books.jpg",
  "images": ["/illustrations/campus-desk-books.jpg"],
  "created_at": "2026-11-24T09:15:00Z",
  "updated_at": "2026-11-24T09:15:00Z",
  "off_shelf_at": null,
  "taken_down_at": null,
  "taken_down_reason": null
}
```

数据只在模块内存中：

- 编辑、下架、重新上架只改当前页面数据；
- 刷新页面后恢复初始 Mock；
- 不会写入数据库，也不会请求后端。

### 2.3 列表与筛选

- 状态筛选：全部 / 在售 / 已下架 / 违规下架，带数量。
- 筛选逻辑注意区分两个维度：
  - `status`：`on_sale` / `off_shelf`；
  - `moderation_status`：`normal` / `taken_down`。
  - “违规下架”按 `moderation_status` 筛选，不按 `status`。
- 列表使用卡片式布局：
  - 封面（`ProductCover`）；
  - 标题、分类、发布时间；
  - 价格（`price_cents` → 元）；
  - 状态标签；
  - 操作按钮。
- 图片状态：
  - 无图：显示“暂无图片”；
  - URL 非空但加载失败：显示“图像加载失败”。
- 分页：每页 5 条，可切换 5/10/20。
- 空状态：当前筛选无商品时显示“当前筛选条件下没有商品”+「发布商品」。
- 加载/错误：请求 Mock 时显示 loading；异常显示错误 + 重新加载。

### 2.4 操作

| 操作 | 行为 | 是否调用后端 |
| --- | --- | --- |
| 查看 | 打开本地详情弹窗，展示封面、标题、价格、分类、时间、联系方式、描述、违规原因/下架时间 | ❌ 不调用 |
| 编辑 | 打开表单弹窗，回填标题、分类、价格、描述、联系方式；保存后更新本地列表 | ❌ 不调用 |
| 下架 | 二次确认后把 `on_sale` 改为 `off_shelf`，记录本地 `off_shelf_at` | ❌ 不调用 |
| 重新上架 | 二次确认后把 `off_shelf` 改为 `on_sale`，清空 `off_shelf_at` | ❌ 不调用 |
| 违规下架商品 | 只读：不显示编辑/下架/重新上架按钮，只显示违规原因 | ❌ 不调用 |
| 发布商品 | 跳转 `/products/create` | 该页面自身是否接接口与本次无关 |

编辑表单校验：

- 标题必填、≤64；
- 分类必选；
- 价格 >0、≤100000 元，使用 `yuanToCents`；
- 描述必填、≤1000；
- 联系方式必填、≤100。

### 2.5 与现有页面的关系

- 「我的发布」页面仍保留三个 Tab：
  - 我的商品：本次实现；
  - 我的失物：保持原空状态；
  - 我的跑腿：保持原空状态。
- 个人中心首页 `ProfileView.vue` 未修改，「我的发布」入口仍指向 `/profile/posts`。
- 没有新增商品详情页；「查看」使用本地弹窗，避免跳到依赖后端的商品详情页。

---

## 3. 实现效果

### 3.1 普通用户

登录用户 2（林同学）进入 `/profile/posts` →「我的商品」：

- 看到 6 条自己的商品：101、103、105、106、107、108；
- 状态统计：
  - 全部 6；
  - 在售 3；
  - 已下架 2；
  - 违规下架 1；
- 可按状态筛选、分页；
- 可查看、编辑、下架/重新上架；
- 违规下架商品只读；
- 商品 101 显示封面；无封面商品显示“暂无图片”；
- 不显示用户 3 的商品 102。

### 3.2 管理员

- 进入「我的商品」时显示管理员提示；
- `onMounted` 会 `router.replace('/admin/products')`，引导到后台商品管理；
- 不会展示个人商品列表，也不会出现“编辑/下架”按钮；
- 这实现了“普通用户 / 后台管理者进入不同页面”的权限限制。

### 3.3 未登录

- 路由守卫会先拦截到 `/login`；
- 若组件仍被渲染，会显示“请先登录后查看我的商品”。

### 3.4 刷新后的效果

- 页面重新加载后，Mock 数据恢复初始值；
- 本地编辑、下架、重新上架的结果不保留；
- 这是“暂不接接口”的预期行为，不是数据丢失 bug。

---

## 4. 现有缺口与分歧

### 4.1 后端接口缺口

| 缺口 | 现状 | 影响 |
| --- | --- | --- |
| `GET /api/v1/products/mine` | V3 商品模块没有该接口 | 无法获取当前用户全部商品 |
| 鉴权 | 商品写接口无鉴权，`seller_id` 写死 2 | 无法判断“我的”商品，无法做 401/403 |
| 卖家归属 | 编辑/下架无归属校验 | 任何人可操作他人商品 |
| 列表封面 | 公开列表不返回封面；没有 `/mine` | 个人商品列表只能 Mock 封面 |
| 时间字段 | 商品列表/详情不返回 `created_at`、`updated_at` | 无法展示发布时间/更新时间 |
| 分类接口 | 无 `/products/categories` | 前端使用本地静态分类 |
| 图片上传 | 无 `/products/images` | 只能使用图片 URL，不能上传文件 |
| 重新上架 | 只有下架接口，没有上架接口 | 前端“重新上架”只能本地演示 |
| 我的商品分页/筛选 | 无服务端接口 | 当前只能前端 Mock + 本地筛选 |
| 静态图片 | 后端未挂载 `/static`，种子图片文件不存在 | 真实封面会 404 |

### 4.2 前端当前分歧

| 项目 | 当前实现 | 目标 |
| --- | --- | --- |
| 数据来源 | 本地 `myProductsMock.js` | `GET /products/mine` |
| 用户范围 | 按 `seller_id` 本地过滤 | 服务端按 Token 过滤 |
| 编辑 | 本地修改内存 | `PUT /products/{id}` |
| 下架 | 本地改状态 | `PUT /products/{id}/off-shelf` |
| 重新上架 | 本地改状态 | 需新增 `PUT /products/{id}/on-shelf` |
| 分页/筛选 | 前端 slice | 服务端分页 + `status` 查询参数 |
| 状态 | `status` 与 `moderation_status` 分离 | 后端返回两个字段 |
| 权限 | 前端根据 `userInfo.role` 判断 | 后端 Token + 角色/归属校验 |

### 4.3 建议补齐的接口

#### （1）我的商品列表

```http
GET /api/v1/products/mine?status=all&page=1&page_size=10
Authorization: Bearer <token>
```

参数：

| 参数 | 类型 | 说明 |
| --- | --- | --- |
| `status` | string | `all` / `on_sale` / `off_shelf` / `taken_down` |
| `page` | int | 默认 1 |
| `page_size` | int | 默认 10，最大 100 |

响应 `data`：

```json
{
  "items": [
    {
      "id": "101",
      "seller_id": "2",
      "seller_name": "林同学",
      "category_id": 1,
      "category_name": "书籍教材",
      "title": "软件工程导论（第六版）九成新",
      "price_cents": 2500,
      "cover_image_url": "/static/uploads/products/101_1.jpg",
      "status": "on_sale",
      "moderation_status": "normal",
      "created_at": "2026-11-24T09:15:00Z",
      "updated_at": "2026-11-24T09:15:00Z",
      "off_shelf_at": null
    }
  ],
  "total": 6,
  "page": 1,
  "page_size": 10
}
```

要求：

- 从 Token 解析当前用户，禁止前端传 `seller_id`；
- 只返回当前用户商品；
- 包含三种状态；
- 封面取 `product_images.sort_order = 1`；
- `taken_down` 按 `moderation_status` 过滤，不按 `status`。

#### （2）编辑商品

```http
PUT /api/v1/products/{id}
Authorization: Bearer <token>
```

- 仅卖家本人或管理员；
- 支持 `title`、`price_cents`、`category_id`、`description`、`contact_info`、`images`；
- 非本人 403；不存在 404；状态不允许 409。

#### （3）下架商品

```http
PUT /api/v1/products/{id}/off-shelf
Authorization: Bearer <token>
```

- 仅卖家本人；
- 仅 `on_sale` 可下架；
- 成功写 `status=off_shelf`、`off_shelf_at`。

#### （4）重新上架（当前后端没有）

```http
PUT /api/v1/products/{id}/on-shelf
Authorization: Bearer <token>
```

- 仅卖家本人；
- 仅 `off_shelf` 可重新上架；
- 成功写 `status=on_sale`、`off_shelf_at=null`；
- 违规下架商品不能由卖家恢复。

#### （5）分类接口（可选）

```http
GET /api/v1/products/categories
```

- 返回 6 个分类；
- 前端可从静态常量切换到接口获取。

---

## 5. 权限矩阵

| 角色 | `/profile` | `/profile/posts` | `我的商品` Tab | 后台商品管理 |
| --- | --- | --- | --- | --- |
| 未登录 | 需登录 | 需登录 | 需登录 | 需登录 |
| 普通用户 | 可进入 | 可进入 | 可进入，仅自己的商品 | 无权限 |
| 管理员 | 可进入 | 可进入 | 被引导到 `/admin/products` | 可进入 |

说明：

- 普通用户不能进入后台商品管理；
- 管理员不进入个人商品管理，统一走后台；
- 管理员引导使用前端 `router.replace`，未新增路由级角色守卫；若需要更严格的全局守卫，可在路由层增加 `requiresRole`。

---

## 6. 本地查看方式

当前登录页尚未接通真实认证。若需要在本地查看“我的商品”效果，可手动写入演示登录态：

```js
// 浏览器控制台
localStorage.setItem('ct_access_token', 'demo-token')
localStorage.setItem('ct_user_info', JSON.stringify({
  id: '2',
  username: 'lin_stu',
  nickname: '林同学',
  role: 'user',
  is_active: true
}))
```

然后访问：

```text
http://localhost:5173/profile/posts
```

管理员演示：

```js
localStorage.setItem('ct_user_info', JSON.stringify({
  id: '1',
  username: 'admin01',
  nickname: '平台管理员',
  role: 'admin',
  is_active: true
}))
```

访问“我的商品”应被引导到 `/admin/products`。

> 这只是本地演示登录态，不是真实认证；正式环境必须使用成员 7 的登录接口和 Token。

---

## 7. 验证

- 已执行 `npm run build`，构建通过。
- 未调用任何后端接口；`MyProductList.vue` 未导入 `@/utils/request` 或 `productApi.js`。
- 未修改 `ProfileView.vue`、后端、数据库、原接口契约文档。
- 由于登录未接通，未进行真实登录后的端到端验证；本地演示需按第 6 节写入演示登录态。

---

## 8. 涉及文件汇总

```text
CampusTrading-mainV3/
└── frontend/src/views/profile/
    ├── MyPostsView.vue        # 修改：我的商品 Tab 引入 MyProductList
    ├── MyProductList.vue      # 新增：我的商品列表与操作
    └── myProductsMock.js      # 新增：本地 Mock 数据与本地操作
```
