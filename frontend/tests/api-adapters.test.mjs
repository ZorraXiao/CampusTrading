import test from 'node:test'
import assert from 'node:assert/strict'
import {
  buildErrandCreatePayload,
  buildErrandListParams,
  normalizeErrand,
} from '../src/api/errand-adapter.js'
import {
  buildAdminBanRequest,
  buildAdminModerationRequest,
  buildPersonalActionRequest,
  normalizeAdminItem,
} from '../src/features/profile-admin/adapter.js'

test('normalizeErrand flattens nested publisher and accepter for detail and list views', () => {
  const normalized = normalizeErrand({
    id: '302',
    publisher: { id: '3', nickname: '周同学', avatar_url: '/a.png' },
    accepter: { id: '2', nickname: '林同学', avatar_url: '/b.png' },
    start_location: '西区打印店',
    end_location: '一教 105',
    fee_cents: 300,
    item_desc: '取报告',
    status: 'in_progress',
  })
  assert.equal(normalized.publisher_id, '3')
  assert.equal(normalized.publisher_nickname, '周同学')
  assert.equal(normalized.accepter_id, '2')
  assert.equal(normalized.accepter_nickname, '林同学')

  const pending = normalizeErrand({
    id: '301',
    publisher: { id: '3', nickname: '周同学' },
    accepter: null,
    status: 'pending',
  })
  assert.equal(pending.accepter_id, null)
  assert.equal(pending.accepter_nickname, null)
})

test('buildErrandListParams strips empty status and keyword to avoid FastAPI 422', () => {
  assert.deepEqual(
    buildErrandListParams({ keyword: '   ', status: '', page: 1, page_size: 10 }),
    { page: 1, page_size: 10 }
  )
  assert.deepEqual(
    buildErrandListParams({ keyword: ' 快递 ', status: 'pending', page: 2, page_size: 20 }),
    { keyword: '快递', status: 'pending', page: 2, page_size: 20 }
  )
})

test('buildErrandCreatePayload drops unsupported image_url and empty contact_info', () => {
  assert.deepEqual(
    buildErrandCreatePayload({
      start_location: ' 北门 ',
      end_location: ' 宿舍 ',
      fee_cents: 500,
      item_desc: ' 代取快递 ',
      contact_info: '   ',
      image_url: 'data:image/png;base64,abc',
    }),
    {
      start_location: '北门',
      end_location: '宿舍',
      fee_cents: 500,
      item_desc: '代取快递',
    }
  )
  assert.deepEqual(
    buildErrandCreatePayload({
      start_location: '北门',
      end_location: '宿舍',
      fee_cents: 500,
      item_desc: '代取快递',
      contact_info: '13800000002',
    }),
    {
      start_location: '北门',
      end_location: '宿舍',
      fee_cents: 500,
      item_desc: '代取快递',
      contact_info: '13800000002',
    }
  )
})

test('buildAdminBanRequest aligns with PATCH /admin/users/{id}/status contract', () => {
  assert.deepEqual(buildAdminBanRequest('4', true, { reason: '发布违规广告' }), {
    method: 'patch',
    url: '/admin/users/4/status',
    data: { is_active: false, reason: '发布违规广告' },
  })
  assert.deepEqual(buildAdminBanRequest('4', false, { reason: '人工复核通过' }), {
    method: 'patch',
    url: '/admin/users/4/status',
    data: { is_active: true, reason: '人工复核通过' },
  })
})

test('buildAdminModerationRequest aligns take-down, restore, and delete with PATCH /status', () => {
  assert.deepEqual(buildAdminModerationRequest('products', '101', 'take-down', { reason: '广告' }), {
    method: 'patch',
    url: '/admin/products/101/status',
    data: { action: 'take_down', reason: '广告' },
  })
  assert.deepEqual(buildAdminModerationRequest('lost-found', '201', 'restore', { reason: '复核通过' }), {
    method: 'patch',
    url: '/admin/lost-found/201/status',
    data: { action: 'restore', reason: '复核通过' },
  })
  assert.deepEqual(buildAdminModerationRequest('errands', '301', 'delete', { reason: '恶意信息' }), {
    method: 'patch',
    url: '/admin/errands/301/status',
    data: { action: 'soft_delete', reason: '恶意信息' },
  })
})

test('buildPersonalActionRequest uses correct HTTP verbs for all 3 modules', () => {
  assert.deepEqual(buildPersonalActionRequest('products', '101', 'off-shelf'), {
    method: 'put',
    url: '/products/101/off-shelf',
  })
  assert.deepEqual(buildPersonalActionRequest('lost-found', '201', 'resolve'), {
    method: 'patch',
    url: '/lost-found/201/resolve',
  })
  assert.deepEqual(buildPersonalActionRequest('errands', '302', 'deliver'), {
    method: 'post',
    url: '/errands/302/deliver',
  })
  assert.deepEqual(buildPersonalActionRequest('errands', '303', 'complete'), {
    method: 'post',
    url: '/errands/303/complete',
  })
})

test('normalizeAdminItem fills publisher_nickname from owner_nickname or seller_name', () => {
  const product = normalizeAdminItem({
    id: '101',
    owner_id: '2',
    owner_nickname: '林同学',
    seller_name: '林同学',
    title: '课本',
    category_id: '1',
  })
  assert.equal(product.publisher_nickname, '林同学')
  assert.equal(product.category_name, '书籍教材')
})
