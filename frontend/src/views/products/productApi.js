// 二手交易模块 · 真实后端接口封装（V3）。
//
// 说明：
// 1. 该文件只负责“请求 + 字段适配”，页面不直接依赖后端 v0 的字段差异。
// 2. V3 后端当前 v0 返回整数 id、price 元字符串，列表也没有封面/发布时间/
//    category_id/seller_id；这里统一适配成页面使用的 V2/阶段一契约字段：
//    id 字符串、price_cents、cover_image_url、created_at 等。
// 3. 后端暂不支持 keyword/category_id 时，列表采用“拉全量 + 前端过滤”的
//    V1 联调方式；后端补齐搜索后，可直接改成服务端分页。
// 4. 后端暂未实现图片上传与分类接口，图片仍以 URL 数组提交；分类使用静态常量。
//
// 目标契约（后端升级后应直接返回）：
//  - GET  /api/v1/products?page=&page_size=&keyword=&category_id=
//  - GET  /api/v1/products/{id}
//  - POST /api/v1/products     请求体使用 price_cents
//  - GET  /api/v1/products/categories
//  - POST /api/v1/products/images（multipart，待后端实现）

import request from '@/utils/request'
import { formatCentsToYuan, yuanToCents } from '@/utils/format'

/** 商品分类，与 db/init/01_schema.sql 的初始分类一致。 */
export const PRODUCT_CATEGORIES = [
  { id: 1, code: 'books', name: '书籍教材', sort_order: 10 },
  { id: 2, code: 'electronics', name: '数码电子', sort_order: 20 },
  { id: 3, code: 'daily', name: '生活用品', sort_order: 30 },
  { id: 4, code: 'sports', name: '运动户外', sort_order: 40 },
  { id: 5, code: 'clothing', name: '服饰鞋包', sort_order: 50 },
  { id: 6, code: 'others', name: '其他闲置', sort_order: 99 },
]

const CATEGORY_ID_BY_NAME = new Map(
  PRODUCT_CATEGORIES.map((category) => [category.name, category.id])
)

export function categoryNameOf(categoryId) {
  return (
    PRODUCT_CATEGORIES.find((category) => category.id === Number(categoryId))?.name || ''
  )
}

function normalizeImageList(images) {
  if (!Array.isArray(images)) return []
  return [...new Set(images.map((image) => String(image || '').trim()).filter(Boolean))]
}

function normalizePriceCents(item) {
  const raw = item?.price_cents
  if (raw !== null && raw !== undefined && raw !== '') {
    const numeric = Number(raw)
    if (Number.isFinite(numeric) && numeric >= 0) return Math.round(numeric)
  }

  const legacyPrice = item?.price
  if (legacyPrice !== null && legacyPrice !== undefined && String(legacyPrice).trim() !== '') {
    const cents = yuanToCents(String(legacyPrice).trim())
    if (Number.isFinite(cents) && cents >= 0) return cents
  }

  return null
}

function normalizeCategoryId(item) {
  if (item?.category_id !== null && item?.category_id !== undefined && item?.category_id !== '') {
    const numeric = Number(item.category_id)
    if (Number.isFinite(numeric)) return numeric
  }
  return CATEGORY_ID_BY_NAME.get(item?.category_name) ?? null
}

function normalizeId(value) {
  return value !== null && value !== undefined ? String(value) : ''
}

/**
 * 把后端 v0 / 未来 v1 的商品对象统一成页面契约。
 * 后端缺失的字段保留 null，页面按“未知/占位”展示，不凭空伪造数据。
 */
function normalizeProduct(item = {}) {
  const images = normalizeImageList(item.images)
  const coverImage =
    (typeof item.cover_image_url === 'string' && item.cover_image_url.trim()) ||
    (typeof item.image_url === 'string' && item.image_url.trim()) ||
    images[0] ||
    null

  return {
    ...item,
    id: normalizeId(item.id),
    price_cents: normalizePriceCents(item),
    cover_image_url: coverImage,
    category_id: normalizeCategoryId(item),
    seller_id:
      item.seller_id !== null && item.seller_id !== undefined
        ? String(item.seller_id)
        : null,
    created_at: item.created_at || null,
    updated_at: item.updated_at || null,
    images,
    moderation_status: item.moderation_status || 'normal',
    off_shelf_at: item.off_shelf_at || null,
  }
}

function normalizeListData(payload) {
  const items = Array.isArray(payload?.items) ? payload.items : []
  return {
    items: items.map(normalizeProduct),
    total: Number(payload?.total) || items.length,
    page: Number(payload?.page) || 1,
    page_size: Number(payload?.page_size) || items.length,
  }
}

/**
 * 拉取全部在售商品（V1 联调方式）。
 *
 * 后端 v0 的 /products 只支持 page/page_size，不支持 keyword/category_id，
 * 因此先按 100 条/页拉完，再由页面做本地筛选与分页。
 * 后端补齐搜索参数后，可把本函数替换为单次服务端分页请求。
 */
export async function fetchAllProducts({ pageSize = 100, maxPages = 10 } = {}) {
  const first = await request.get('/products', {
    params: { page: 1, page_size: pageSize },
  })
  const firstData = normalizeListData(first?.data)
  let items = firstData.items

  const pageCount = Math.min(
    Math.max(1, Math.ceil(firstData.total / pageSize)),
    maxPages
  )

  if (pageCount > 1) {
    const rest = await Promise.all(
      Array.from({ length: pageCount - 1 }, (_, index) =>
        request.get('/products', {
          params: { page: index + 2, page_size: pageSize },
        })
      )
    )
    rest.forEach((response) => {
      items = items.concat(normalizeListData(response?.data).items)
    })
  }

  // 按 id 去重，避免后端分页边界异常导致重复卡片
  const seen = new Set()
  return items.filter((item) => {
    if (!item.id || seen.has(item.id)) return false
    seen.add(item.id)
    return true
  })
}

/** 商品详情。 */
export async function fetchProductDetail(id) {
  const response = await request.get(`/products/${id}`)
  return normalizeProduct(response?.data)
}

/** 卖家下架本人商品。 */
export async function offShelfProduct(id) {
  const response = await request.put(`/products/${encodeURIComponent(id)}/off-shelf`)
  return response?.data
}

/**
 * 发布商品。
 * 页面传 V2 契约的 price_cents；后端 v0 仍接收 price 元字符串，这里做最后适配。
 */
export async function createProduct(payload) {
  const priceCents = Number(payload?.price_cents)
  const response = await request.post('/products', {
    title: String(payload?.title || '').trim(),
    price: formatCentsToYuan(Number.isFinite(priceCents) ? priceCents : 0),
    category_id: Number(payload?.category_id),
    description: String(payload?.description || '').trim(),
    contact_info: String(payload?.contact_info || '').trim(),
    images: normalizeImageList(payload?.images),
  })

  const createdId = response?.data?.id
  return { id: normalizeId(createdId) }
}

/** 商品分类。后端未提供分类接口，先返回与数据库一致的静态常量。 */
export async function fetchProductCategories() {
  return PRODUCT_CATEGORIES.map((category) => ({ ...category }))
}

/** 价格展示：优先 price_cents，兼容后端迁移期的 price 元字符串。 */
export function formatProductPrice(product) {
  if (!product) return '--'

  const cents = product.price_cents
  if (cents !== null && cents !== undefined && Number.isFinite(Number(cents))) {
    return formatCentsToYuan(Number(cents))
  }

  const price = product.price
  if (price !== null && price !== undefined && String(price).trim() !== '') {
    return String(price).trim()
  }

  return '--'
}
