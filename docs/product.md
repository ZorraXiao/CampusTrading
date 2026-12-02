# 二手交易模块 · V3 前端接入说明与接口契约

> - **适用工程**：`CampusTrading-mainV3`
> - **编写日期**：2026-12-02
> - **前端范围**：`frontend/src/views/products` 下的商品大厅、商品详情、发布商品，以及供个人中心复用的 `MyProductList` 组件
> - **后端范围**：`backend/app/modules/product` 当前 v0
> - **数据库范围**：`db/init/01_schema.sql`、`db/init/02_seed.sql`（阶段二设计，未修改）
> - **状态**：商品三页已接入真实后端；`MyProductList` 为纯前端本地 Mock 组件，**尚未接入 `MyPostsView`**；`MyPostsView.vue` 已回退 V0。未修改后端与数据库；个人中心首页 `ProfileView.vue` 未修改。

---

## 1. 修改后和增加的文件

### 1.1 修改的文件

| 文件 | 地址 | 修改内容 |
| --- | --- | --- |
| `ProductListView.vue` | `CampusTrading-mainV3/frontend/src/views/products/ProductListView.vue` | 从页面骨架改为 V2 商品大厅界面；接入真实后端；本地关键词/分类筛选与分页；商品卡片、空状态、错误重试 |
| `ProductDetailView.vue` | `CampusTrading-mainV3/frontend/src/views/products/ProductDetailView.vue` | 从骨架改为 V2 详情布局；接入真实详情接口；恢复右上角“刷新”按钮；图集与缩略图；“暂无图片 / 图像加载失败”；联系方式复制；下架隐私提示 |
| `ProductCreateView.vue` | `CampusTrading-mainV3/frontend/src/views/products/ProductCreateView.vue` | 从“表单结构”骨架改为 V2 发布表单；完成校验、价格分转换、图片 URL 编辑与预览；删除 Mock 提示；提交真实后端并跳转详情 |
| `MyPostsView.vue` | `CampusTrading-mainV3/frontend/src/views/profile/MyPostsView.vue` | 已回退到 V0：不引入 `MyProductList`，三个 Tab 恢复原空状态 |

### 1.2 新增的文件

| 文件 | 地址 | 作用 |
| --- | --- | --- |
| `ProductCover.vue` | `CampusTrading-mainV3/frontend/src/views/products/ProductCover.vue` | 商品封面/缩略图组件；无图显示“暂无图片”，URL 非空但加载失败显示“图像加载失败” |
| `productApi.js` | `CampusTrading-mainV3/frontend/src/views/products/productApi.js` | 商品真实接口封装；把后端 v0 字段适配为页面使用的 V2/阶段一契约字段；分类常量；价格格式化；全量拉取（V1 联调方式） |
| `MyProductList.vue` | `CampusTrading-mainV3/frontend/src/views/products/MyProductList.vue` | 个人中心「我的商品」管理组件；状态筛选、分页、查看/编辑/下架/重新上架、普通用户/管理员权限门禁；当前未被页面引入 |
| `myProductsMock.js` | `CampusTrading-mainV3/frontend/src/views/products/myProductsMock.js` | 「我的商品」本地 Mock 数据；本地编辑、下架、重新上架函数 |
| 本说明文档 | `CampusTrading-mainV3/docs/product.md` | 记录文件、实现过程、效果、后端差异与接口契约 |
| 我的商品组件说明 | `CampusTrading-mainV3/docs/product-center.md` | 记录「我的商品」组件的文件、实现过程、权限、Mock 与接口建议 |

### 1.3 未修改但相关的文件

| 文件 | 说明 |
| --- | --- |
| `frontend/src/router/index.js` | **未修改**。V3 中 `products/create` 原本已经是 `requiresAuth: true`，因此条件（3）无需改路由即可满足 |
| `frontend/src/utils/request.js` | 未修改；复用现有 Axios 实例、Token 注入与错误提示 |
| `frontend/src/components/*` | 未修改；复用 `PageHeader`、`SearchBar`、`EmptyState`、`StatusTag`、`AppPagination` 等 |
| `frontend/src/views/profile/ProfileView.vue` | **未修改**；个人中心首页保持原样 |
| `frontend/src/views/profile/MyErrandsView.vue` | 未修改；「我的接单任务」仍是原空状态 |
| `backend/app/modules/product/*` | 未修改；前端适配其 v0 返回 |
| `db/init/*.sql` | 未修改；不新增表、不新增字段、不修改图片约束 |

> 商品三页的源码改动在 `frontend/src/views/products`；`MyProductList` 组件也在该目录，但 `MyPostsView.vue` 已回退 V0，组件当前没有挂载到页面；未修改后端与数据库。

---

## 2. 实现过程、实现效果与实现功能

### 2.1 实现过程

1. 以 V2 的商品大厅/详情/发布三页作为 UI 基础，保留 Editorial 暖调纸感风格、卡片布局、分页、空状态与表单结构。
2. 新建 `productApi.js`，用 `@/utils/request` 调用 V3 后端 `/api/v1/products`，不再使用任何 Mock 数据。
3. 在 `productApi.js` 中增加字段适配层：
   - 后端 v0 的整数 `id` → 页面字符串 `id`；
   - 后端 v0 的 `price` 元字符串 → 页面 `price_cents`（整数分）；
   - 详情 `images` → `cover_image_url` 与 `images`；
   - 后端缺失的 `category_id` 按 `category_name` 映射；`seller_id`、`created_at` 等缺失字段保留 `null`。
4. 商品大厅采用 V1 的联调方式：由于后端 v0 只支持 `page/page_size`，先按 100 条/页拉全量，再在前端做关键词/分类筛选与分页。
5. 新建 `ProductCover.vue`，统一处理：
   - 无 URL：显示“暂无图片”；
   - URL 非空但图片加载失败：显示“图像加载失败”。
6. 详情页恢复“刷新”按钮，调用 `fetchProductDetail` 重新请求；图集缩略图也使用 `ProductCover`，不再自动删除失败缩略图，而是显示失败文案。
7. 发布页删除 Mock 提示，提交时把 `price_cents` 适配为后端 v0 的 `price` 元字符串，图片仍以 URL 数组提交。
8. 执行 `npm install`、`npm run build`，构建通过。
9. 成员 4 提供个人中心「我的商品」本地 Mock 组件（`views/products/MyProductList.vue`）：不接现有商品接口，按登录角色限制普通用户/管理员，支持列表、筛选、分页、查看、编辑、下架与重新上架；`MyPostsView.vue` 已回退 V0，组件暂未接入。

### 2.2 商品大厅实现效果

**界面**

- 顶部导航、页脚由 `MainLayout` 统一提供。
- 标题「商品大厅」+ 右上角「发布商品」。
- 特色横幅 + 7 个快捷分类 Chip：全部闲置、书籍教材、数码电子、生活用品、运动户外、服饰鞋包、其他闲置。
- 搜索栏：关键词 + 分类下拉，Chip 与下拉同步。
- 商品区：件数、商品卡片网格、状态标签、价格、卖家、查看详情。
- 底部：总条数、每页条数、页码、跳页。
- 无数据：空状态；请求失败：错误状态 + 重新加载。

**功能**

- 页面加载时调用 `GET /api/v1/products`（按 100 条/页循环拉取）。
- 关键词过滤：标题、卖家昵称、分类名。
- 分类过滤：`category_id` 或分类名。
- 分页：对过滤后的数组做前端 `slice`，每页默认 12 条，可切换 8/12/24/48。
- 点击卡片跳转 `/products/:id`。
- 点击「发布商品」跳转 `/products/create`。

**数据现状**

- 后端 v0 列表只返回 `id/title/price/category_name/seller_name/status`，不返回封面。
- 因此当前商品卡片统一显示「暂无图片」。
- 数据库种子只有 101、102 两件在售商品（103 已下架、104 违规下架），列表默认只显示 2 条，不是 V2 Mock 的 16 条。

### 2.3 商品详情实现效果

**界面**

- 返回「商品大厅」、标题、商品编号、右上角「刷新」按钮。
- 左侧：商品大图 + 缩略图；右侧：分类、状态、标题、价格、卖家、分类、发布时间、描述、联系方式、交易提示、操作按钮。
- 没有“最近更新”行。
- 已下架商品：显示“该商品已下架，联系方式与交易入口已关闭”，联系方式隐藏、联系卖家禁用。

**功能**

- `GET /api/v1/products/{id}` 获取详情。
- 点击刷新：重新请求当前商品详情，按钮 loading，不整页刷新。
- 图集：`cover_image_url` + `images` 去重；点击缩略图切换大图。
- 图片状态：
  - 无图片：大图/缩略图显示“暂无图片”；
  - URL 非空但加载失败：显示“图像加载失败”；
  - 不再自动剔除失败缩略图。
- 联系方式复制：`navigator.clipboard.writeText`，失败降级为消息提示。
- 404/请求失败：空状态 + 重新加载 + 返回大厅。
- 发布时间：后端 v0 不返回 `created_at`，当前显示 `--`。

### 2.4 发布商品实现效果

**界面**

- 返回「商品大厅」、标题「发布商品」、右上角「填入示例」。
- 表单：商品标题、分类、价格（元）、描述、联系方式、图片 URL（最多 6 张，首张封面预览）。
- 取消 / 确认发布。
- **已删除**原“Mock 演示模式 / 只写入浏览器内存”的 `el-alert` 及其样式。

**功能**

- 校验：标题必填 ≤64；分类必选；价格 >0 且 ≤100000 元；描述必填 ≤1000；联系方式必填 ≤100；图片 URL 格式/数量。
- 价格：`yuanToCents` 把元转整数分，避免浮点误差。
- 图片：动态添加/删除，首张封面预览；预览使用 `ProductCover`，无图/失败分别显示文案。
- 提交：`POST /api/v1/products`，请求体由适配层转换成后端 v0 的 `price` 元字符串。
- 成功：提示并跳转 `/products/{id}`；失败：提示后端错误。
- 发布页路由在 V3 中原本就是 `requiresAuth: true`，与失物/跑腿发布页一致，未修改路由。

### 2.5 条件（1）（2）（3）的完成情况

| 条件 | 完成情况 | 说明 |
| --- | --- | --- |
| （1）无图显示“暂无图片”；URL 非空加载失败显示“图像加载失败” | ✅ 已完成 | 由 `ProductCover.vue` 统一处理；列表、详情大图、缩略图、发布预览均生效 |
| （2）删除发布商品的 Mock 提示 | ✅ 已完成 | 删除 `el-alert` 与 `.create-alert` 样式；发布页不再声称“只写入浏览器内存” |
| （3）恢复商品发布 `requiresAuth` | ✅ 已满足 | V3 的 `router/index.js` 中 `products/create` 原本已是 `requiresAuth: true`，无需修改；由于限制不能改非 products 文件，保持原样 |

### 2.6 数据库层面的符合情况

未修改数据库，使用的都是阶段二已有设计：

- `products`：`title`、`price_cents`、`description`、`contact_info`、`status`、`category_id`、`seller_id` 等；
- `product_images`：`image_url`、`file_size_bytes`、`mime_type`、`sort_order`（1–6，1 为封面）；
- 图片只存 URL，不存二进制；没有缩略图字段；
- 未新增表、未新增列、未修改约束；
- 图片“暂无/加载失败”是前端渲染状态，不需要数据库字段。

### 2.7 个人中心「我的商品」组件（纯前端 Mock，尚未接入）

**位置**

- 组件：`frontend/src/views/products/MyProductList.vue`（成员 4 提供）；
- Mock 数据：`frontend/src/views/products/myProductsMock.js`；
- `frontend/src/views/profile/MyPostsView.vue` 已回退 V0，**当前没有引入该组件**，页面仍显示“你还没有发布过闲置商品”。

**权限（接入后生效）**

| 登录状态/角色 | 效果 |
| --- | --- |
| 未登录 | 路由守卫拦截到 `/login`；组件内显示“请先登录”兜底 |
| 普通用户 | 只看到 `seller_id` 等于当前用户 ID 的商品 |
| 后台管理者 | 不显示个人商品列表；`onMounted` 执行 `router.replace('/admin/products')` 引导到后台商品管理 |
| 缺少用户 ID | 显示“登录信息不完整，请重新登录” |

**数据**

- 本地预置 7 条商品：用户 2 有 6 条（101、103、105、106、107、108），用户 3 有 1 条（102）；
- 覆盖在售、已下架、违规下架；
- 字段与 V2/阶段一契约一致：字符串 ID、`price_cents`、`cover_image_url`、`created_at`、`status`、`moderation_status` 等。

**功能**

- 状态筛选：全部 / 在售 / 已下架 / 违规下架，带数量；
- 分页：每页 5 条，可切换 5/10/20；
- 商品卡片：封面、标题、分类、发布时间、价格、状态；
- 图片：无图“暂无图片”，加载失败“图像加载失败”；
- 查看：本地详情弹窗；
- 编辑：本地表单弹窗，回填标题/分类/价格/描述/联系方式，保存后更新列表；
- 下架/重新上架：二次确认后本地改状态；
- 违规下架：只读，不显示编辑/下架/上架；
- 所有操作只改内存，刷新后恢复初始 Mock；不发起任何后端请求。

**接入方式（由成员 6 执行）**

```vue
<!-- frontend/src/views/profile/MyPostsView.vue -->
<script setup>
import MyProductList from '@/views/products/MyProductList.vue'
</script>

<el-tab-pane label="我的商品" name="products">
  <MyProductList />
</el-tab-pane>
```

**与后端的关系**

- `MyProductList.vue` 不导入 `@/utils/request` 或 `productApi.js`；
- 后端当前没有 `GET /products/mine`，因此本组件无法接真实数据；
- 详细缺口、权限矩阵和建议接口见 [个人中心我的商品组件说明](./product-center.md)。

---

## 3. 与后端连接的实现情况

### 3.1 前端实际调用的接口

| 前端功能 | 请求 | 后端当前状态 |
| --- | --- | --- |
| 商品大厅 | `GET /api/v1/products?page=1&page_size=100` | 已实现；只支持 `page/page_size` |
| 商品详情 | `GET /api/v1/products/{id}` | 已实现 |
| 发布商品 | `POST /api/v1/products` | 已实现；接收 `price` 元字符串；`seller_id` 写死 2 |
| 刷新详情 | 再次 `GET /api/v1/products/{id}` | 已实现 |
| 我的商品 | 本地 Mock 组件，未接入页面 | 后端无 `GET /products/mine`；`MyProductList` 已提供但未挂载 |
| 分类 | 前端静态常量 | 后端未提供分类接口 |
| 图片上传 | 前端只填 URL | 后端无上传接口 |

### 3.2 后端有、前端未接 API 的部分

| 后端能力 | 接口/位置 | 前端现状 |
| --- | --- | --- |
| 编辑商品 | `PUT /api/v1/products/{id}` | `MyProductList` 有本地编辑弹窗，但组件未接入页面，也未接该接口 |
| 下架商品 | `PUT /api/v1/products/{id}/off-shelf` | `MyProductList` 有本地下架/重新上架按钮，但组件未接入页面，也未接该接口 |
| 商品详情图片列表 | `ProductDetailData.images` | 已展示 |
| 商品下架/违规隐藏联系方式 | `service.get_product_detail` | 已按状态展示提示并隐藏 |

### 3.3 前端有、后端无对应实现的部分

| 前端需要 | 当前使用方式 | 后端缺口 |
| --- | --- | --- |
| 字符串商品 ID | 适配层把整数转字符串 | 后端返回整数 |
| `price_cents` 金额 | 适配层由 `price` 转分 | 后端返回/接收 `price` 元字符串 |
| 列表封面 `cover_image_url` | 列表卡片使用；当前无值显示“暂无图片” | 列表接口不返回封面 |
| 列表发布时间 `created_at` | 详情显示；当前为 `--` | 后端不返回 |
| `category_id` | 按 `category_name` 反查静态分类 | 后端不返回 |
| `seller_id` | 详情/后续卖家操作需要 | 后端不返回 |
| 服务端关键词/分类筛选 | 当前前端本地筛选 | 后端只支持 `page/page_size` |
| 分类接口 | 前端静态常量 | 无 `GET /products/categories` |
| 图片上传 | 仅 URL 输入 | 无 `POST /products/images` |
| 我的商品 | 已提供本地 Mock 组件（普通用户）；管理员引导后台；组件未挂载 | 无 `GET /products/mine` |
| 我的商品编辑/下架/上架 | 组件内本地内存操作 | 无归属校验；无重新上架接口 |
| 真实卖家归属 | 未实现 | `seller_id` 写死 2，无鉴权 |

### 3.4 连接后的实际效果

- 商品大厅/详情/发布确实发起真实网络请求，不再读取 Mock；`MyProductList` 仍为本地 Mock 组件且未挂载；
- 后端有数据时列表/详情可显示；后端不可用时显示错误状态；
- 新建商品写入 `products` 与 `product_images`，刷新后仍在；
- 但受后端 v0 字段限制：
  - 列表无封面，卡片统一“暂无图片”；
  - 详情无发布时间，显示 `--`；
  - 列表无服务端搜索，当前是前端过滤；
  - 新商品卖家固定为 2，无法按当前登录用户归属；
  - 种子图片 `/static/uploads/...` 无静态服务，详情图会显示“图像加载失败”。

### 3.5 我的商品的连接现状

- `MyProductList.vue` 已提供，位于 `frontend/src/views/products/`，是**纯前端本地 Mock 组件**；
- 组件内部支持普通用户查看/编辑/下架/重新上架自己的 Mock 商品，管理员引导到 `/admin/products`；
- `MyPostsView.vue` 已回退 V0，**组件当前没有被任何页面引入**，所以访问 `/profile/posts` 仍看到原空状态；
- 后端没有 `/products/mine`，也没有重新上架接口，因此不能直接切换到真实数据；
- 本地操作刷新后恢复初始值，不属于真实持久化；
- 是否接入、何时接入由成员 6 决定，接入方式见 2.7。

---

## 4. 接口契约（V3 当前 + 前端目标）

> 形式参考：[V3 失物招领 & 跑腿接口契约](./api-contract.md)；内容参考：`CampusTrading-mainV2/docs/二手交易模块页面核对与后端数据库说明.md`。
>
> 标记：
> - **V3 现状**：当前后端实际返回/接收；
> - **前端适配**：V3 前端已做的归一化；
> - **目标契约**：建议后端升级后冻结的字段。

### 4.1 通用约定

| 约定 | 说明 |
| --- | --- |
| 接口前缀 | `/api/v1` |
| 响应结构 | `{ code, message, data }`；成功 `code=SUCCESS` |
| 字段命名 | `snake_case` |
| 主键/外键 | **目标**为十进制字符串；V3 后端 v0 仍为整数 |
| 金额 | **目标**为整数分 `price_cents`；V3 后端 v0 使用 `price` 元字符串 |
| 时间 | **目标**为 UTC ISO 8601；V3 后端 v0 不返回时间 |
| 分页 | `page`（默认 1）、`page_size`（默认 10，最大 100）；列表 `data` 为 `{ items, total, page, page_size }` |
| 鉴权 | **目标**写操作 Bearer Token；V3 后端暂无鉴权，`seller_id` 写死 2 |

### 4.2 数据模型

| 字段 | 类型 | 说明 | V3 现状 |
| --- | --- | --- | --- |
| `id` | string | 商品 ID | 整数 |
| `seller_id` | string | 卖家 ID | 列表/详情不返回 |
| `seller_name` | string | 卖家昵称 | 已返回 |
| `category_id` | int | 分类 ID（1–6） | 不返回 |
| `category_name` | string | 分类名称 | 已返回 |
| `title` | string | 标题（≤64） | 已返回 |
| `price_cents` | int | 价格（分，>0） | 返回 `price` 元字符串 |
| `description` | string | 描述 | 详情返回 |
| `contact_info` | string \| null | 联系方式；下架/违规隐藏 | 详情返回，下架为 `null` |
| `status` | string | `on_sale` / `off_shelf` | 已返回 |
| `moderation_status` | string | `normal` / `taken_down` | 不返回 |
| `cover_image_url` | string \| null | 封面图 URL | 不返回 |
| `images` | string[] | 图片 URL 列表，按 `sort_order` 排序 | 详情返回 |
| `created_at` | string | 发布时间（UTC） | 不返回 |
| `updated_at` | string \| null | 更新时间（UTC） | 不返回 |
| `off_shelf_at` | string \| null | 下架时间（UTC） | 不返回 |

**数据库对应**：

- `products`：`id`、`seller_id`、`category_id`、`title`、`price_cents`、`description`、`contact_info`、`status`、`off_shelf_at`、`moderation_status`、`created_at`、`updated_at` 等；
- `product_images`：`product_id`、`image_url`、`file_size_bytes`、`mime_type`、`sort_order`（1–6，1 为封面）。

### 4.3 列表 `GET /api/v1/products`

**V3 现状查询参数**

| 参数 | 类型 | 必填 | 说明 |
| --- | --- | --- | --- |
| `page` | int | 否 | 默认 1 |
| `page_size` | int | 否 | 默认 10，最大 100 |

**目标契约新增参数**

| 参数 | 类型 | 必填 | 说明 |
| --- | --- | --- | --- |
| `keyword` | string | 否 | ≤100 字符，匹配标题/描述；是否匹配卖家昵称需冻结 |
| `category_id` | int | 否 | 1–6；非法值 422 |
| `sort` | string | 否 | `created_at`（默认）/ `price` |
| `order` | string | 否 | `desc`（默认）/ `asc` |

**V3 现状响应示例**

```json
{
  "code": "SUCCESS",
  "message": "ok",
  "data": {
    "page": 1,
    "page_size": 10,
    "total": 2,
    "items": [
      {
        "id": 101,
        "title": "软件工程导论（第六版）九成新",
        "price": "25.00",
        "category_name": "书籍教材",
        "seller_name": "林同学",
        "status": "on_sale"
      }
    ]
  }
}
```

**目标契约响应示例**

```json
{
  "code": "SUCCESS",
  "message": "ok",
  "data": {
    "page": 1,
    "page_size": 10,
    "total": 2,
    "items": [
      {
        "id": "101",
        "title": "软件工程导论（第六版）九成新",
        "price_cents": 2500,
        "cover_image_url": "/static/uploads/products/101_1.jpg",
        "category_id": 1,
        "category_name": "书籍教材",
        "seller_id": "2",
        "seller_name": "林同学",
        "status": "on_sale",
        "created_at": "2026-11-21T06:00:00Z"
      }
    ]
  }
}
```

**前端适配**

- 整数 `id` → 字符串；
- `price` → `price_cents`；
- `category_name` → `category_id`（静态映射）；
- 缺失的 `cover_image_url`、`seller_id`、`created_at` 保留 `null`；
- 由于后端不支持筛选，当前前端拉全量后本地过滤。

### 4.4 详情 `GET /api/v1/products/{id}`

**V3 现状响应示例**

```json
{
  "code": "SUCCESS",
  "message": "ok",
  "data": {
    "id": 101,
    "title": "软件工程导论（第六版）九成新",
    "price": "25.00",
    "category_name": "书籍教材",
    "seller_name": "林同学",
    "description": "课本干净无涂画，附期末笔记，图书馆面交。",
    "contact_info": "13800000002",
    "status": "on_sale",
    "images": ["/static/uploads/products/101_1.jpg"]
  }
}
```

**目标契约补充字段**

- `id` 字符串、`price_cents`、`cover_image_url`、`category_id`、`seller_id`、`moderation_status`、`created_at`、`updated_at`、`off_shelf_at`；
- 下架/违规时 `contact_info = null`；
- `images` 按 `sort_order` 升序。

**前端适配**

- `images[0]` 作为 `cover_image_url`；
- 缺失字段保留 `null`；页面显示“发布时间 --”；
- 图片失败显示“图像加载失败”，无图显示“暂无图片”。

### 4.5 发布 `POST /api/v1/products`

**V3 现状请求体**

```json
{
  "title": "软件工程导论（第六版）九成新",
  "price": "25.00",
  "category_id": 1,
  "description": "课本干净无涂画……",
  "contact_info": "13800000002",
  "images": ["/illustrations/campus-desk-books.jpg"]
}
```

- 无鉴权；`seller_id` 后端写死 2；
- 响应 `data` 为 `{ "id": 105 }`（整数）。

**目标契约请求体**

```json
{
  "title": "软件工程导论（第六版）九成新",
  "price_cents": 2500,
  "category_id": 1,
  "description": "课本干净无涂画……",
  "contact_info": "13800000002",
  "images": ["/static/uploads/products/105_1.jpg"]
}
```

- 需要 Bearer Token；
- 卖家从 Token 解析，**禁止**前端传 `seller_id`；
- 成功建议 201，`data` 为 `{ "id": "105" }`。

**前端适配**

- 页面使用 `price_cents`；提交前转成后端 v0 的 `price` 元字符串；
- 图片仍是 URL 数组；
- 发布成功后跳转 `/products/{id}`。

### 4.6 编辑 `PUT /api/v1/products/{id}`（后端有，前端未接）

**V3 现状请求体**

```json
{
  "title": "可选",
  "price": "可选，元字符串",
  "description": "可选",
  "category_id": 1
}
```

- 后端已实现，但无归属校验、无状态校验；
- 商品详情页没有编辑入口；「我的商品」已有本地编辑弹窗，但只改内存，未接该接口。

**目标契约**

- 仅卖家本人或管理员；
- 支持 `title`、`price_cents`、`category_id`、`description`、`contact_info`、`images`；
- 非本人 403，不存在 404，状态不允许 409。

### 4.7 下架 `PUT /api/v1/products/{id}/off-shelf`（后端有，前端未接）

- 后端已实现：`UPDATE products SET status='off_shelf', off_shelf_at=NOW()`；
- 「我的商品」已有本地下架/重新上架按钮，但只改内存，未调用该接口；
- 后端没有“重新上架”接口，前端本地重新上架只能用于演示；
- 目标契约：仅卖家本人；`on_sale` 才能下架；成功后 `status=off_shelf`，大厅不再展示，详情隐藏联系方式。

### 4.8 分类 `GET /api/v1/products/categories`（前端有需求，后端无）

**前端现状**

- 使用 `productApi.js` 中的静态 `PRODUCT_CATEGORIES`（6 类）；
- 与 `db/init/01_schema.sql` 的分类一致，但可能随数据库变更而漂移。

**建议契约**

```http
GET /api/v1/products/categories
```

```json
{
  "code": "SUCCESS",
  "message": "ok",
  "data": [
    { "id": 1, "code": "books", "name": "书籍教材", "sort_order": 10 },
    { "id": 2, "code": "electronics", "name": "数码电子", "sort_order": 20 }
  ]
}
```

### 4.9 我的商品 `GET /api/v1/products/mine`（组件已提供，未接入；后端无）

**前端现状**

- `frontend/src/views/products/MyProductList.vue` 已实现列表、状态筛选、分页、查看、编辑、下架、重新上架；
- 数据来自 `frontend/src/views/products/myProductsMock.js`，**不调用后端**；
- 组件当前**没有被 `MyPostsView.vue` 引入**，页面仍为 V0 空状态；
- 普通用户只看到 `seller_id` 等于当前用户 ID 的 Mock 商品；
- 管理员不进入个人商品列表，`onMounted` 引导到 `/admin/products`；
- 编辑/下架/重新上架只改内存，刷新后恢复。

**建议契约**

```http
GET /api/v1/products/mine?status=all&page=1&page_size=10
Authorization: Bearer <token>
```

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

规则：

- 从 Token 解析当前用户，**禁止前端传 `seller_id`**；
- 只返回当前用户商品；
- `status` 与 `moderation_status` 分离：`taken_down` 按 `moderation_status` 过滤；
- 封面取 `product_images.sort_order = 1`；
- 未登录 401；管理员不应通过该接口管理他人商品（走后台接口）。

**配套写接口**

| 操作 | 建议接口 | 说明 |
| --- | --- | --- |
| 编辑 | `PUT /api/v1/products/{id}` | 仅卖家本人；支持标题/价格/分类/描述/联系方式/图片 |
| 下架 | `PUT /api/v1/products/{id}/off-shelf` | 仅卖家本人；`on_sale` 才能下架 |
| 重新上架 | `PUT /api/v1/products/{id}/on-shelf` | **当前后端没有**；仅卖家本人；`off_shelf` 才能上架 |

**前端切换方式**

后端 `/products/mine` 就绪、成员 6 将组件接入 `MyPostsView` 后，把 `MyProductList.vue` 中的 `listMyProducts / updateMyProduct / offShelfMyProduct / onShelfMyProduct` 替换为真实请求即可，页面结构不需要重写。

### 4.10 图片上传 `POST /api/v1/products/images`（前端/后端均无）

**前端需求**：发布页从“填 URL”升级为“选择文件上传”，并返回可访问 URL。

**建议契约**（可参考 V3 失物招领 `POST /lost-found/with-image` 的 multipart 实现）：

```http
POST /api/v1/products/images
Authorization: Bearer <token>
Content-Type: multipart/form-data
```

| 字段 | 类型 | 必填 | 说明 |
| --- | --- | --- | --- |
| `file` | file | 是 | JPEG/PNG/WebP，≤5MB |

成功响应：

```json
{
  "code": "SUCCESS",
  "message": "ok",
  "data": {
    "url": "/static/uploads/products/xxx.jpg",
    "file_size_bytes": 245120,
    "mime_type": "image/jpeg"
  }
}
```

规则：

- 服务端校验文件头、大小、像素；
- 单商品 1–6 张，`sort_order=1` 为封面；
- 返回的 URL 用于创建/编辑商品的 `images`；
- 失败返回 422/413/415，不能写入半条图片记录。

### 4.11 契约分歧汇总

| 项目 | V3 后端 v0 | V3 前端适配/目标 | 状态 |
| --- | --- | --- | --- |
| 商品 ID | 整数 | 字符串 | 前端已适配，后端待改 |
| 金额 | `price` 元字符串 | `price_cents` 整数分 | 前端已适配，后端待改 |
| 列表封面 | 无 | `cover_image_url`，当前 null | 后端缺字段 |
| 列表发布时间 | 无 | `created_at`，当前 null | 后端缺字段 |
| `category_id` / `seller_id` | 无 | 分类按名称映射；卖家 null | 后端缺字段 |
| 搜索/分类筛选 | 仅 `page/page_size` | 前端本地过滤 | 后端待加 `keyword/category_id` |
| 鉴权 | 无 | 路由要求登录；后端不校验 | 后端待接 Token |
| 卖家归属 | 写死 2 | 无 seller_id 可判断 | 后端待改 |
| 图片上传 | 无 | 仅 URL 输入 | 双方均缺 |
| 分类接口 | 无 | 静态常量 | 后端待加 |
| 我的商品 | 无 `GET /products/mine` | 本地 Mock 组件已提供，未接入页面；普通用户/管理员逻辑在组件内 | 前端组件已有，接入与后端均待补 |
| 我的商品编辑/下架 | 有接口但无归属校验 | 本地编辑/下架/重新上架已做，未接后端 | 前端界面已有，联调待补 |
| 重新上架 | 无接口 | 本地可重新上架 | 后端待加 |
| 编辑/下架（商品详情页） | 有接口 | 详情页无卖家操作按钮 | 前端待补 |
| 错误码 | 通用 `NOT_FOUND` 等 | 页面显示错误信息 | 目标 `PRODUCT_NOT_FOUND` |

---

## 5. 构建与验证

- 已执行 `npm install` 与 `npm run build`，应用构建通过。
- 商品大厅/详情/发布已从 Mock 改为真实 `request` 调用。
- `MyProductList.vue` 当前未被任何页面 import，不会进入应用构建 chunk；已单独用 Vue SFC 编译器检查通过。
- 组件仍为本地 Mock，不请求后端；已测试 Mock 逻辑：
  - 用户 2 返回 6 条，用户 3 返回 1 条；
  - 状态统计为全部 6、在售 3、已下架 2、违规下架 1；
  - 下架、重新上架、编辑均能在内存中生效。
- 由于以下原因，未进行完整的前后端运行验证：
  1. `backend/requirements.txt` 仍缺 `sqlalchemy`、`pymysql`、`cryptography`，后端启动会失败；
  2. `backend/app/modules/product/service.py` 的数据库连接写死为 `127.0.0.1:3306`；
  3. 登录表单未接通，`requiresAuth` 的发布页与个人中心在当前环境无法正常进入；
  4. 种子商品图片 `/static/uploads/products/...` 没有静态文件服务；
  5. 数据库种子只有 2 条在售商品；
  6. `MyPostsView.vue` 已回退 V0，`MyProductList` 未挂载；后端也没有 `/products/mine`，当前无法在页面中查看组件效果。

---

## 6. 参考文件

- V3 现有接口契约形式：[docs/api-contract.md](./api-contract.md)
- V2 页面核对与后端数据库说明：`CampusTrading-mainV2/docs/二手交易模块页面核对与后端数据库说明.md`
- 前端页面：
  - [ProductListView.vue](../frontend/src/views/products/ProductListView.vue)
  - [ProductDetailView.vue](../frontend/src/views/products/ProductDetailView.vue)
  - [ProductCreateView.vue](../frontend/src/views/products/ProductCreateView.vue)
  - [ProductCover.vue](../frontend/src/views/products/ProductCover.vue)
  - [productApi.js](../frontend/src/views/products/productApi.js)
  - [MyPostsView.vue](../frontend/src/views/profile/MyPostsView.vue)
  - [MyProductList.vue](../frontend/src/views/products/MyProductList.vue)
  - [myProductsMock.js](../frontend/src/views/products/myProductsMock.js)
- 相关文档：
  - [个人中心我的商品组件说明](./product-center.md)
  - [V3 失物招领 & 跑腿接口契约](./api-contract.md)
- 后端：
  - [product router](../backend/app/modules/product/router.py)
  - [product schema](../backend/app/modules/product/schema.py)
  - [product service](../backend/app/modules/product/service.py)
- 数据库：
  - [建表脚本](../db/init/01_schema.sql)
  - [种子数据](../db/init/02_seed.sql)
