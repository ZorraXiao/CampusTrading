// 个人中心 ·「我的商品」本地 Mock 数据。
//
// 说明：
// - 该文件只服务前端个人中心“我的商品”Tab，不调用后端，也不依赖现有商品接口；
// - 字段按阶段一/V2 契约组织：字符串 ID、price_cents 整数分、UTC ISO 8601、
//   snake_case、status 与 moderation_status 分离；
// - 数据保存在模块内存：编辑、下架、重新上架只改当前页面数据，刷新后恢复初始值；
// - 后端补齐 GET /api/v1/products/mine 后，用真实接口替换本文件的读取函数即可。

const LATENCY = 260

function delay(ms = LATENCY) {
  return new Promise((resolve) => setTimeout(resolve, ms))
}

function clone(value) {
  return JSON.parse(JSON.stringify(value))
}

const products = [
  {
    id: '101',
    seller_id: '2',
    seller_name: '林同学',
    category_id: 1,
    category_name: '书籍教材',
    title: '软件工程导论（第六版）九成新',
    price_cents: 2500,
    description: '课本干净无涂画，附赠期末复习笔记，图书馆一楼面交。',
    contact_info: '13800000002',
    status: 'on_sale',
    moderation_status: 'normal',
    cover_image_url: '/illustrations/campus-desk-books.jpg',
    images: ['/illustrations/campus-desk-books.jpg'],
    created_at: '2026-11-24T09:15:00Z',
    updated_at: '2026-11-24T09:15:00Z',
    off_shelf_at: null,
    taken_down_at: null,
    taken_down_reason: null,
  },
  {
    id: '103',
    seller_id: '2',
    seller_name: '林同学',
    category_id: 3,
    category_name: '生活用品',
    title: '宿舍桌面折叠小风扇',
    price_cents: 1800,
    description: 'USB 充电三档风速，已线下成交，暂时下架留档。',
    contact_info: '13800000002',
    status: 'off_shelf',
    moderation_status: 'normal',
    cover_image_url: null,
    images: [],
    created_at: '2026-11-21T08:00:00Z',
    updated_at: '2026-11-22T05:00:00Z',
    off_shelf_at: '2026-11-22T05:00:00Z',
    taken_down_at: null,
    taken_down_reason: null,
  },
  {
    id: '105',
    seller_id: '2',
    seller_name: '林同学',
    category_id: 2,
    category_name: '数码电子',
    title: '罗技 K380 蓝牙键盘',
    price_cents: 5500,
    description: '支持三台设备切换，按键正常，附原装电池。',
    contact_info: '13800000002',
    status: 'on_sale',
    moderation_status: 'normal',
    cover_image_url: null,
    images: [],
    created_at: '2026-11-29T12:15:00Z',
    updated_at: '2026-11-29T12:15:00Z',
    off_shelf_at: null,
    taken_down_at: null,
    taken_down_reason: null,
  },
  {
    id: '106',
    seller_id: '2',
    seller_name: '林同学',
    category_id: 6,
    category_name: '其他闲置',
    title: '测试违规商品（治理状态示例）',
    price_cents: 100,
    description: '用于演示“违规下架”状态：卖家只读，不可重新上架。',
    contact_info: '13800000002',
    status: 'on_sale',
    moderation_status: 'taken_down',
    cover_image_url: null,
    images: [],
    created_at: '2026-11-30T06:10:00Z',
    updated_at: '2026-11-30T07:00:00Z',
    off_shelf_at: null,
    taken_down_at: '2026-11-30T07:00:00Z',
    taken_down_reason: '示例：包含违规内容',
  },
  {
    id: '107',
    seller_id: '2',
    seller_name: '林同学',
    category_id: 4,
    category_name: '运动户外',
    title: '迪卡侬 5 号篮球',
    price_cents: 4500,
    description: '上学期体育课使用，气密性良好，已重新打气。',
    contact_info: '13800000002',
    status: 'on_sale',
    moderation_status: 'normal',
    cover_image_url: null,
    images: [],
    created_at: '2026-11-27T11:45:00Z',
    updated_at: '2026-11-27T11:45:00Z',
    off_shelf_at: null,
    taken_down_at: null,
    taken_down_reason: null,
  },
  {
    id: '108',
    seller_id: '2',
    seller_name: '林同学',
    category_id: 5,
    category_name: '服饰鞋包',
    title: '经典款帆布鞋 42 码',
    price_cents: 4500,
    description: '仅试穿一次，鞋底干净，附原鞋盒。',
    contact_info: '13800000002',
    status: 'off_shelf',
    moderation_status: 'normal',
    cover_image_url: null,
    images: [],
    created_at: '2026-11-23T06:40:00Z',
    updated_at: '2026-11-24T02:00:00Z',
    off_shelf_at: '2026-11-24T02:00:00Z',
    taken_down_at: null,
    taken_down_reason: null,
  },
  {
    id: '102',
    seller_id: '3',
    seller_name: '周同学',
    category_id: 2,
    category_name: '数码电子',
    title: '罗技无线静音鼠标 M330',
    price_cents: 6800,
    description: '带接收器，支持现场试机。',
    contact_info: '13800000003',
    status: 'on_sale',
    moderation_status: 'normal',
    cover_image_url: null,
    images: [],
    created_at: '2026-11-21T07:30:00Z',
    updated_at: '2026-11-21T07:30:00Z',
    off_shelf_at: null,
    taken_down_at: null,
    taken_down_reason: null,
  },
]

/** 查询当前用户的全部商品（不调用后端）。 */
export async function listMyProducts({ sellerId } = {}) {
  await delay()
  const normalizedSellerId =
    sellerId === null || sellerId === undefined ? '' : String(sellerId)

  return products
    .filter((product) => !normalizedSellerId || product.seller_id === normalizedSellerId)
    .map((product) => clone(product))
    .sort((a, b) => b.created_at.localeCompare(a.created_at))
}

/** 本地编辑商品：只修改当前内存数据，刷新后恢复。 */
export async function updateMyProduct(id, patch = {}) {
  await delay(180)
  const product = products.find((item) => item.id === String(id))
  if (!product) {
    const error = new Error('商品不存在')
    error.status = 404
    throw error
  }

  const fields = ['title', 'category_id', 'category_name', 'price_cents', 'description', 'contact_info']
  fields.forEach((field) => {
    if (Object.prototype.hasOwnProperty.call(patch, field) && patch[field] !== undefined) {
      product[field] = patch[field]
    }
  })
  product.updated_at = new Date().toISOString()
  return clone(product)
}

/** 本地下架：on_sale + normal → off_shelf。 */
export async function offShelfMyProduct(id) {
  await delay(180)
  const product = products.find((item) => item.id === String(id))
  if (!product) {
    const error = new Error('商品不存在')
    error.status = 404
    throw error
  }
  if (product.moderation_status === 'taken_down') {
    const error = new Error('违规下架商品不能由卖家操作')
    error.status = 409
    throw error
  }
  if (product.status !== 'on_sale') {
    const error = new Error('当前状态不允许下架')
    error.status = 409
    throw error
  }

  product.status = 'off_shelf'
  product.off_shelf_at = new Date().toISOString()
  product.updated_at = product.off_shelf_at
  return clone(product)
}

/** 本地重新上架：off_shelf + normal → on_sale。 */
export async function onShelfMyProduct(id) {
  await delay(180)
  const product = products.find((item) => item.id === String(id))
  if (!product) {
    const error = new Error('商品不存在')
    error.status = 404
    throw error
  }
  if (product.moderation_status === 'taken_down') {
    const error = new Error('违规下架商品不能由卖家恢复')
    error.status = 409
    throw error
  }
  if (product.status !== 'off_shelf') {
    const error = new Error('当前状态不允许重新上架')
    error.status = 409
    throw error
  }

  product.status = 'on_sale'
  product.off_shelf_at = null
  product.updated_at = new Date().toISOString()
  return clone(product)
}
